"""
FastAPI Gateway for InterViwe-AR
Handles WebSocket connections from Quest 3 and coordinates uAgents
"""
import asyncio
import json
import os
import uuid
import random
import math
import time
from typing import Dict, Optional, Set
from datetime import datetime
import logging

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv

from storage import StorageManager
from groq_stt import get_groq_stt
from conversation_logger import ConversationLogger
from interview_analyzer import get_analyzer
from dashboard_generator import parse_conversations, generate_dashboard_html

load_dotenv()

# Configure logging
log_level = os.getenv("LOG_LEVEL", "INFO")
logging.basicConfig(
    level=getattr(logging, log_level),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("gateway")

# Demo mode - sends simulated data if agents aren't providing updates
DEMO_MODE = os.getenv("DEMO_MODE", "true").lower() == "true"

# Track startup time for uptime metrics
STARTUP_TIME = time.time()

app = FastAPI(
    title="InterViwe-AR Gateway",
    description="Real-time speech coaching system for Meta Quest 3",
    version="1.0.0"
)

# CORS configuration (SECURITY: Never use wildcard in production)
allowed_origins_str = os.getenv("ALLOWED_ORIGINS", "")
if not allowed_origins_str:
    logger.warning(
        "⚠️  ALLOWED_ORIGINS not set! Using localhost defaults. "
        "Set explicit origins in .env for production!"
    )
    allowed_origins = ["http://localhost:5500", "http://127.0.0.1:5500"]
else:
    allowed_origins = [origin.strip() for origin in allowed_origins_str.split(",")]
    logger.info(f"✓ CORS enabled for origins: {allowed_origins}")

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global state
active_sessions: Dict[str, dict] = {}
hud_subscribers: Set[WebSocket] = set()

# Shared real-time metrics state (updated by audio processor, read by HUD updater)
realtime_metrics = {
    "pace_wpm": 0,
    "tension": 0.5,
    "trigger_rate_per_min": 0,  # Now stores total filler count
    "pause_ratio": 0,  # Now stores total pause count
    "suggestions": ["Waiting for speech..."],
    "next_questions": ["Start speaking to begin analysis."]
}
realtime_metrics_lock = asyncio.Lock()  # Thread-safe access

# Queues with size limits to prevent memory leaks
# Audio: ~2 seconds at 50ms chunks = 40 frames, use 100 for safety
# HUD: ~75 seconds at 1.5s intervals = 50 updates
audio_queue = asyncio.Queue(maxsize=100)
hud_data_queue = asyncio.Queue(maxsize=50)

# Storage manager
storage = StorageManager(
    persist_dir=os.getenv("CHROMA_PERSIST_DIR", "./chroma_data")
)

# Conversation logger
conversation_logger = ConversationLogger(
    logs_dir=os.getenv("CONVERSATION_LOGS_DIR", "./logs/conversations")
)


class SessionRequest(BaseModel):
    use_asi_one: bool = False


class HUDUpdate(BaseModel):
    pace_wpm: float
    tension: float
    cue: str
    pause_ratio: float
    trigger_rate_per_min: float
    loudness_var: float
    pitch_instability: Optional[float] = None
    session_id: Optional[str] = None


async def generate_groq_suggestions_and_questions(
    pace_wpm: float, 
    tension: float, 
    fillers_per_min: float,
    pause_ratio: float,
    recent_text: str = "",
    speaking_duration: float = 0
) -> dict:
    """
    Generate suggestions and next questions using Groq's LLaMA model
    Returns dict with 'suggestions' and 'next_questions' arrays
    """
    groq_api_key = os.getenv("GROQ_API_KEY", "")
    if not groq_api_key:
        return {
            "suggestions": ["Monitor candidate's responses carefully."],
            "next_questions": ["Can you tell me more about that?"]
        }

    try:
        from groq import Groq
        
        client = Groq(api_key=groq_api_key)

        # Determine status
        pace_status = "slow" if pace_wpm < 105 else ("fast" if pace_wpm > 155 else "good")
        tension_status = "low" if tension < 0.3 else ("high" if tension > 0.65 else "moderate")
        filler_status = "high" if fillers_per_min > 15 else ("moderate" if fillers_per_min > 10 else "low")
        pause_status = "low" if pause_ratio < 0.15 else ("high" if pause_ratio > 0.35 else "normal")

        # Build contextual prompt
        duration_str = f"{speaking_duration:.0f} seconds" if speaking_duration < 60 else f"{speaking_duration/60:.1f} minutes"
        
        prompt = f"""You are coaching an INTERVIEWER analyzing a candidate.

CANDIDATE STATE (over {duration_str}):
- Pace: {pace_wpm:.0f} WPM ({pace_status})
- Stress: {tension*100:.0f}% ({tension_status})
- Fillers: {fillers_per_min:.1f}/min ({filler_status})
- Pauses: {pause_ratio*100:.0f}% ({pause_status})

RECENT SPEECH: "{recent_text[-150:]}"

Provide:
1. ONE suggestion for interviewer (max 12 words)
2. ONE follow-up question to ask (max 15 words)

Format: SUGGESTION: <text> | QUESTION: <text>"""

        # Generate with Groq LLaMA
        completion = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": "You coach interviewers. Suggest how to respond to candidate's state and what question to ask next. Be concise and actionable."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.7,
            max_completion_tokens=60,
            top_p=0.9
        )

        response = completion.choices[0].message.content.strip()
        
        # Parse response
        suggestion = "Monitor candidate responses."
        question = "Can you elaborate on that?"
        
        if "|" in response:
            parts = response.split("|")
            if len(parts) >= 2:
                suggestion = parts[0].replace("SUGGESTION:", "").strip().strip('"\'')
                question = parts[1].replace("QUESTION:", "").strip().strip('"\'')
        
        logger.info(f"✓ Groq AI - Suggestion: {suggestion} | Question: {question}")
        
        return {
            "suggestions": [suggestion],
            "next_questions": [question]
        }

    except Exception as e:
        logger.error(f"Groq AI error: {type(e).__name__}: {str(e)}")
        return {
            "suggestions": ["Observe candidate's comfort level."],
            "next_questions": ["Tell me more about your experience."]
        }


async def demo_data_generator():
    """
    Generate simulated HUD updates for demo/testing
    Runs when DEMO_MODE=true and no real agent data is flowing
    Uses ASI:One for coaching cues if API key is set
    """
    logger.info("🚀 Demo data generator task STARTING...")
    await asyncio.sleep(2)  # Wait for startup

    use_asi = bool(os.getenv("ASI_ONE_API_KEY", ""))
    if use_asi:
        logger.info("✓ Demo data generator started with ASI:One coaching")
    else:
        logger.info("✓ Demo data generator started (rule-based cues)")

    demo_cues = [
        "Great composure—keep this rhythm.",
        "Pause two seconds; breathe.",
        "Increase pace slightly.",
        "Lower pitch—speak from the chest.",
        "You're rushing—slow by 20 WPM.",
        "Perfect pacing—steady as you go.",
        "Reduce tension—relax shoulders.",
        "Excellent delivery—maintain this flow."
    ]

    t = 0
    while True:
        try:
            # Generate realistic varying metrics
            base_pace = 130 + 20 * math.sin(t / 10)  # Oscillate between 110-150
            base_tension = 0.5 + 0.2 * math.sin(t / 15 + 1.5)  # Oscillate 0.3-0.7

            pace = base_pace + random.uniform(-5, 5)
            tension = max(0, min(1, base_tension + random.uniform(-0.1, 0.1)))

            # Try ASI:One for cue generation every 5 updates
            cue = None
            if use_asi and t % 5 == 0:
                cue = await generate_asi_coaching_cue(pace, tension)

            # Fallback to rule-based
            if not cue:
                cue = demo_cues[int(t / 5) % len(demo_cues)]

            demo_data = {
                "pace_wpm": pace,
                "tension": tension,
                "cue": cue,
                "pause_ratio": 0.15 + random.uniform(-0.05, 0.05),
                "trigger_rate_per_min": 8 + random.uniform(-2, 2),
                "loudness_var": 0.3 + random.uniform(-0.1, 0.1),
                "pitch_instability": 0.4 + random.uniform(-0.1, 0.1)
            }

            # Send to HUD queue
            logger.info(f"📤 Demo data generator putting data into queue (iteration {t}): Pace={demo_data['pace_wpm']}, Tension={demo_data['tension']}")
            await hud_data_queue.put(demo_data)
            logger.debug(f"✅ Data queued successfully (queue size: {hud_data_queue.qsize()})")

            t += 1
            await asyncio.sleep(1.5)  # Update every 1.5s like real broadcaster

        except Exception as e:
            logger.error(f"✗ Demo generator error: {e}")
            await asyncio.sleep(1)


async def realtime_hud_updater():
    """
    Periodic HUD updater for real-time mode
    Sends HUD updates every 1.5 seconds using shared realtime_metrics state
    Works exactly like demo mode but uses real data from Groq processing
    """
    logger.info("🚀 Real-time HUD updater task STARTED")
    await asyncio.sleep(2)  # Wait for startup

    iteration = 0
    while True:
        try:
            # Read current metrics from shared state (thread-safe)
            async with realtime_metrics_lock:
                hud_data = {
                    "pace_wpm": realtime_metrics["pace_wpm"],
                    "tension": realtime_metrics["tension"],
                    "trigger_rate_per_min": realtime_metrics["trigger_rate_per_min"],
                    "pause_ratio": realtime_metrics["pause_ratio"],
                    "suggestions": realtime_metrics["suggestions"],
                    "next_questions": realtime_metrics["next_questions"]
                }

            # Send to HUD queue (just like demo mode!)
            logger.info(f"📤 Real-time HUD updater sending data (iteration {iteration}): Pace={hud_data['pace_wpm']:.0f}, Tension={hud_data['tension']:.2f}")
            await hud_data_queue.put(hud_data)

            iteration += 1
            await asyncio.sleep(1.5)  # Update every 1.5s - SAME AS DEMO MODE!

        except Exception as e:
            logger.error(f"✗ Real-time HUD updater error: {e}")
            await asyncio.sleep(1)


async def real_time_audio_processor():
    """
    Process real audio using Groq Whisper for ultra-fast transcription
    Analyzes speech and generates metrics in real-time
    Maintains full conversation context for intelligent feedback
    """
    logger.info("✓ Real-time audio processor started (Groq Whisper)")
    
    groq_stt = get_groq_stt()
    
    # Start conversation logging session
    session_id = f"live_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    conversation_logger.start_session(session_id)
    
    # Conversation history - maintains full context!
    conversation_history = []  # All transcribed text
    all_words = []  # All words with timestamps
    session_start = time.time()
    last_update = time.time()
    last_backup = time.time()  # For periodic backups
    last_ai_suggestion = 0  # Track last AI suggestion time (5 sec minimum gap)
    last_suggestions = ["Monitor candidate responses."]  # Cache last suggestions
    last_questions = ["Tell me more about that."]  # Cache last questions
    cumulative_speaking_time = 0.0  # Track actual speaking duration (not pauses)
    total_filler_count = 0  # Total count of filler words (not per minute)
    total_pause_count = 0  # Total count of pauses (not ratio)
    last_utterance_time = time.time()  # Track time between utterances for pause detection
    
    # Simplified feature tracking
    current_metrics = {
        "pace_wpm": 0,
        "tension": 0.5,
        "trigger_rate_per_min": 0,
        "pause_ratio": 0.15,
        "loudness_var": 0.3,
        "pitch_instability": 0.4
    }
    
    while True:
        try:
            # Get audio from queue (periodic HUD updater handles continuous updates)
            audio_chunk = await audio_queue.get()
            pcm_data = audio_chunk["audio_data"]

            # Process with Groq Whisper (ultra-fast!)
            result = await groq_stt.process_chunk(pcm_data)
            
            if result and result["text"]:
                text = result["text"]
                word_count = result["word_count"]
                audio_duration = result.get("duration", 0)  # Get actual audio duration
                current_time = time.time()

                # Enhanced logging - Show transcription immediately
                logger.info(f"\n{'='*80}")
                logger.info(f"🎤 GROQ WHISPER TRANSCRIPTION:")
                logger.info(f"   Text: '{text}'")
                logger.info(f"   Word Count: {word_count}")
                logger.info(f"   Duration: {audio_duration:.2f}s")
                logger.info(f"{'='*80}")

                # Detect pause (gap > 2 seconds between utterances)
                # Skip pause detection for first utterance
                time_since_last_utterance = current_time - last_utterance_time
                if time_since_last_utterance > 2.0 and len(conversation_history) > 0:
                    total_pause_count += 1
                    logger.info(f"⏸️  Pause detected ({time_since_last_utterance:.1f}s gap) - Total pauses: {total_pause_count}")
                elif len(conversation_history) == 0:
                    logger.info(f"✅ First utterance - no pause detection (gap was {time_since_last_utterance:.1f}s)")
                last_utterance_time = current_time

                # Track cumulative speaking time (not pauses)
                cumulative_speaking_time += audio_duration

                # Add to conversation history
                conversation_history.append(text)
                all_words.extend(text.split())

                # Log the utterance with timestamp
                conversation_logger.add_utterance(
                    text=text,
                    timestamp=current_time,
                    metrics=None  # Will add after metrics calculation
                )
                
                # Keep only recent history (last 60 seconds worth)
                if len(conversation_history) > 60:
                    conversation_history = conversation_history[-60:]
                
                # Calculate metrics from FULL conversation context
                total_time = current_time - session_start
                
                # Calculate pace based on ACTUAL SPEAKING TIME (not pauses)
                if cumulative_speaking_time > 0:
                    # Use speaking time for accurate WPM
                    speaking_pace = (len(all_words) / cumulative_speaking_time) * 60
                    current_metrics["pace_wpm"] = max(60, min(200, speaking_pace))
                else:
                    current_metrics["pace_wpm"] = 0
                
                # Detect filler words in current utterance and add to total count
                fillers = ["um", "uh", "like", "you know", "sort of", "kind of"]
                fillers_in_utterance = sum(text.lower().count(f) for f in fillers)
                total_filler_count += fillers_in_utterance

                # Store total count instead of per-minute rate
                current_metrics["trigger_rate_per_min"] = total_filler_count  # Now storing total count
                current_metrics["pause_ratio"] = total_pause_count  # Now storing total pause count

                # Get full conversation text for AI suggestions
                full_text = " ".join(conversation_history)

                # Calculate tension from overall performance
                ideal_pace = 130
                pace_deviation = abs(current_metrics["pace_wpm"] - ideal_pace) / ideal_pace
                tension = 0.3 + (pace_deviation * 0.5)
                tension += (current_metrics["trigger_rate_per_min"] / 20) * 0.2
                current_metrics["tension"] = max(0.0, min(1.0, tension))

                # Log calculated metrics
                logger.info(f"\n📊 CALCULATED METRICS:")
                logger.info(f"   Pace: {current_metrics['pace_wpm']:.1f} WPM (target: 130)")
                logger.info(f"   Tension: {current_metrics['tension']:.2f} (0-1 scale)")
                logger.info(f"   Total Fillers: {int(current_metrics['trigger_rate_per_min'])} (um, uh, like, etc.)")
                logger.info(f"   Total Pauses: {int(current_metrics['pause_ratio'])} (gaps > 2s)")
                logger.info(f"   Total Words: {len(all_words)}")
                logger.info(f"   Speaking Time: {cumulative_speaking_time:.1f}s")

                # Generate suggestions only if 1.5+ seconds since last suggestion
                if current_time - last_ai_suggestion >= 1.5:
                    ai_response = await generate_groq_suggestions_and_questions(
                        current_metrics["pace_wpm"],
                        current_metrics["tension"],
                        current_metrics["trigger_rate_per_min"],
                        current_metrics["pause_ratio"],
                        full_text[-500:],  # Last 500 chars of conversation
                        total_time
                    )
                    
                    # Cache and log AI suggestions
                    last_suggestions = ai_response.get("suggestions", ["Monitor candidate responses."])
                    last_questions = ai_response.get("next_questions", ["Tell me more about that."])

                    # Enhanced logging - Show AI suggestions and questions
                    logger.info(f"\n🤖 GROQ LLAMA AI GENERATED:")
                    logger.info(f"   💡 Suggestions:")
                    for i, suggestion in enumerate(last_suggestions, 1):
                        logger.info(f"      {i}. {suggestion}")
                    logger.info(f"   ❓ Next Questions:")
                    for i, question in enumerate(last_questions, 1):
                        logger.info(f"      {i}. {question}")
                    logger.info(f"   ⏱️  Next AI update in 1.5 seconds")

                    if last_suggestions and last_questions:
                        conversation_logger.add_ai_suggestion(
                            suggestion=last_suggestions[0],
                            question=last_questions[0],
                            timestamp=current_time
                        )

                    last_ai_suggestion = current_time
                
                # Use cached suggestions (either new or last ones)
                suggestions = last_suggestions
                questions = last_questions

                # Update shared realtime_metrics state (thread-safe)
                # The periodic HUD updater will read this and send to queue every 1.5s
                async with realtime_metrics_lock:
                    realtime_metrics["pace_wpm"] = current_metrics["pace_wpm"]
                    realtime_metrics["tension"] = current_metrics["tension"]
                    realtime_metrics["trigger_rate_per_min"] = current_metrics["trigger_rate_per_min"]
                    realtime_metrics["pause_ratio"] = current_metrics["pause_ratio"]
                    realtime_metrics["suggestions"] = suggestions
                    realtime_metrics["next_questions"] = questions

                logger.info(f"\n✅ SHARED STATE UPDATED (HUD will auto-update every 1.5s)")
                logger.info(f"{'='*80}\n")
                
                # Log metrics snapshot periodically (every 10 seconds)
                if current_time - last_update >= 10:
                    conversation_logger.add_metrics_snapshot(current_metrics)
                
                # Periodic backup (every 2 minutes)
                if current_time - last_backup >= 120:
                    conversation_logger.save_backup()
                    last_backup = current_time

                last_update = current_time
                
        except Exception as e:
            logger.error(f"✗ Audio processing error: {e}")
            await asyncio.sleep(0.1)


@app.on_event("startup")
async def startup_event():
    """Initialize background tasks"""
    logger.info("🚀 GATEWAY STARTUP EVENT TRIGGERED")
    logger.info(f"📋 DEMO_MODE = {DEMO_MODE}")

    logger.info("📡 Creating HUD broadcaster task...")
    asyncio.create_task(hud_broadcaster())

    if DEMO_MODE:
        logger.info("🎭 Creating demo data generator task...")
        asyncio.create_task(demo_data_generator())
        logger.info("✓ Gateway started with DEMO MODE - sending simulated HUD updates")
    else:
        logger.info("🎤 Creating real-time audio processor task...")
        asyncio.create_task(real_time_audio_processor())
        logger.info("📤 Creating real-time HUD updater task...")
        asyncio.create_task(realtime_hud_updater())
        logger.info("✓ Gateway started with REAL-TIME MODE - using Groq Whisper STT + periodic HUD updates")

    logger.info("✅ All background tasks created")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    # Save current conversation session
    if conversation_logger.current_session:
        logger.info("💾 Saving conversation before shutdown...")
        conversation_logger.end_session()
    
    # End active sessions
    for session_id in list(active_sessions.keys()):
        await end_session_internal(session_id)


@app.get("/")
async def root():
    return {
        "service": "InterViwe-AR Gateway",
        "version": "1.0.0",
        "active_sessions": len(active_sessions),
        "hud_subscribers": len(hud_subscribers),
        "status": "operational"
    }


@app.get("/health")
async def health_check():
    """
    Comprehensive health check endpoint for monitoring
    Returns detailed system status
    """
    uptime = time.time() - STARTUP_TIME
    
    return {
        "status": "healthy",
        "service": "InterViwe-AR Gateway",
        "version": "1.0.0",
        "uptime_seconds": round(uptime, 2),
        "demo_mode": DEMO_MODE,
        "metrics": {
            "active_sessions": len(active_sessions),
            "hud_subscribers": len(hud_subscribers),
            "audio_queue_size": audio_queue.qsize(),
            "hud_queue_size": hud_data_queue.qsize()
        },
        "storage": {
            "enabled": storage.enabled,
            "type": "chromadb" if storage.enabled else "disabled"
        },
        "conversation_logging": {
            "active_session": conversation_logger.current_session is not None,
            "session_summary": conversation_logger.get_session_summary() if conversation_logger.current_session else {}
        }
    }


@app.get("/health/ready")
async def readiness_check():
    """
    Kubernetes-style readiness probe
    Returns 200 if ready to accept traffic, 503 if not
    """
    checks = {
        "gateway": True,
        "storage": storage.enabled or True,  # Optional, so always pass
        "queues": audio_queue.qsize() < 90 and hud_data_queue.qsize() < 45
    }
    
    if all(checks.values()):
        return {
            "status": "ready",
            "checks": checks
        }
    else:
        raise HTTPException(
            status_code=503,
            detail={
                "status": "not_ready",
                "checks": checks
            }
        )


@app.post("/start_session")
async def start_session(request: SessionRequest):
    """
    Start a new coaching session
    Returns session_id and optionally delegates to ASI:One
    """
    session_id = str(uuid.uuid4())[:8]

    session_data = {
        "session_id": session_id,
        "started_at": datetime.now().isoformat(),
        "use_asi_one": request.use_asi_one,
        "metrics": {
            "pace_history": [],
            "tension_history": [],
            "trigger_counts": []
        }
    }

    active_sessions[session_id] = session_data

    # Optional: Delegate to ASI:One for orchestration
    if request.use_asi_one and os.getenv("ASI_API_KEY"):
        await delegate_to_asi_one(session_id)

    logger.info(f"✓ Session {session_id} started (asi_one={request.use_asi_one})")

    return {
        "session_id": session_id,
        "status": "active",
        "asi_orchestrated": request.use_asi_one and os.getenv("ASI_API_KEY") is not None
    }


@app.post("/end_session/{session_id}")
async def end_session(session_id: str):
    """
    End a coaching session and save aggregates
    """
    if session_id not in active_sessions:
        raise HTTPException(status_code=404, detail="Session not found")

    result = await end_session_internal(session_id)
    return result


async def end_session_internal(session_id: str):
    """Internal session cleanup"""
    session = active_sessions.get(session_id)
    if not session:
        return {"status": "not_found"}

    metrics = session["metrics"]

    # Calculate aggregates
    pace_history = metrics.get("pace_history", [])
    tension_history = metrics.get("tension_history", [])
    trigger_counts = metrics.get("trigger_counts", [])

    aggregates = {
        "session_id": session_id,
        "started_at": session["started_at"],
        "ended_at": datetime.now().isoformat(),
        "avg_pace": sum(pace_history) / len(pace_history) if pace_history else 0,
        "peak_pace": max(pace_history) if pace_history else 0,
        "avg_tension": sum(tension_history) / len(tension_history) if tension_history else 0,
        "peak_tension": max(tension_history) if tension_history else 0,
        "top_trigger_rate": max(trigger_counts) if trigger_counts else 0,
        "avg_trigger_rate": sum(trigger_counts) / len(trigger_counts) if trigger_counts else 0
    }

    # Store aggregates (not per-point data)
    storage.save_session_aggregate(aggregates)

    # Cleanup
    del active_sessions[session_id]

    logger.info(f"✓ Session {session_id} ended - aggregates saved")

    return {
        "status": "completed",
        "aggregates": aggregates
    }


@app.get("/conversation/transcript")
async def get_conversation_transcript():
    """Get full conversation transcript as plain text"""
    if not conversation_logger.current_session:
        return {"transcript": "", "message": "No active conversation"}
    
    return {
        "transcript": conversation_logger.get_full_transcript(),
        "summary": conversation_logger.get_session_summary()
    }


@app.post("/conversation/save")
async def save_conversation():
    """Manually save current conversation to file"""
    if not conversation_logger.current_session:
        raise HTTPException(status_code=404, detail="No active conversation to save")
    
    filepath = conversation_logger.end_session()
    
    # Restart a new session
    session_id = f"live_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    conversation_logger.start_session(session_id)
    
    return {
        "status": "saved",
        "filepath": filepath,
        "message": "Conversation saved and new session started"
    }


@app.post("/conversation/analyze")
async def analyze_current_conversation():
    """Analyze current conversation with Claude AI and generate detailed report"""
    if not conversation_logger.current_session:
        raise HTTPException(status_code=404, detail="No active conversation to analyze")
    
    logger.info("🧠 Starting Claude AI analysis of current conversation...")
    
    # Get current conversation data
    conversation_data = conversation_logger.current_session
    
    # Analyze with Claude
    analyzer = get_analyzer()
    analysis = await analyzer.analyze_conversation(conversation_data)
    
    if "error" in analysis:
        raise HTTPException(status_code=500, detail=analysis["message"])
    
    logger.info("✅ Analysis complete")
    
    return {
        "status": "analyzed",
        "session_id": analysis.get("session_id"),
        "analysis": analysis,
        "report_url": f"/conversation/report/{analysis.get('session_id')}"
    }


@app.get("/conversation/analyze/latest")
async def analyze_latest_conversation():
    """Analyze the most recent saved conversation"""
    import glob
    
    # Find latest conversation file
    conversation_files = glob.glob(str(conversation_logger.logs_dir / "backup_*.json"))
    if not conversation_files:
        raise HTTPException(status_code=404, detail="No saved conversations found")
    
    latest_file = max(conversation_files, key=os.path.getmtime)
    
    logger.info(f"🧠 Analyzing latest conversation: {os.path.basename(latest_file)}")
    
    # Load conversation data
    with open(latest_file, 'r') as f:
        conversation_data = json.load(f)
    
    # Analyze with Claude
    analyzer = get_analyzer()
    analysis = await analyzer.analyze_conversation(conversation_data)
    
    if "error" in analysis:
        raise HTTPException(status_code=500, detail=analysis["message"])
    
    logger.info("✅ Analysis complete")
    
    # Save analysis to file
    analysis_file = latest_file.replace(".json", "_analysis.json")
    with open(analysis_file, 'w') as f:
        json.dump(analysis, f, indent=2)
    
    logger.info(f"💾 Analysis saved to {os.path.basename(analysis_file)}")
    
    return {
        "status": "analyzed",
        "session_id": analysis.get("session_id"),
        "analysis": analysis,
        "report_url": f"/conversation/report/{analysis.get('session_id')}",
        "analysis_file": analysis_file
    }


@app.get("/conversation/analyze/session/{session_id}", response_class=HTMLResponse)
async def analyze_session_quick(session_id: str):
    """Quick analysis with suggestions, questions, and summary for a specific session"""
    import glob
    
    logger.info(f"🧠 Analyzing session: {session_id}")
    
    # Find conversation file for this session
    conversation_files = glob.glob(str(conversation_logger.logs_dir / f"*{session_id}*.json"))
    conversation_files = [f for f in conversation_files if not f.endswith('_analysis.json')]
    
    if not conversation_files:
        return HTMLResponse(
            content=generate_error_html("Session Not Found", f"No conversation found for session {session_id}"),
            status_code=404
        )
    
    conversation_file = conversation_files[0]
    
    # Load conversation data
    with open(conversation_file, 'r') as f:
        conversation_data = json.load(f)
    
    # Extract data
    transcript = conversation_data.get('transcript', [])
    ai_suggestions = conversation_data.get('ai_suggestions', [])
    
    # Build conversation summary
    conversation_summary = []
    for utt in transcript:
        time_offset = utt.get('time_offset', 0)
        minutes = int(time_offset // 60)
        seconds = int(time_offset % 60)
        timestamp = f"{minutes}:{seconds:02d}"
        text = utt.get('text', '')
        conversation_summary.append(f"[{timestamp}] {text}")
    
    # Get latest suggestions and questions
    latest_suggestions = []
    latest_questions = []
    
    if ai_suggestions:
        # Group by unique suggestions
        unique_suggestions = {}
        unique_questions = {}
        
        for sug in ai_suggestions:
            suggestion_text = sug.get('suggestion', '')
            question_text = sug.get('next_question', '')
            
            if suggestion_text and suggestion_text not in unique_suggestions:
                unique_suggestions[suggestion_text] = True
                latest_suggestions.append(suggestion_text)
            
            if question_text and question_text not in unique_questions:
                unique_questions[question_text] = True
                latest_questions.append(question_text)
    
    # Calculate stats
    total_words = sum(utt.get('word_count', 0) for utt in transcript)
    utterance_count = len(transcript)
    duration_seconds = int(transcript[-1].get('time_offset', 0)) if transcript else 0
    duration = f"{duration_seconds // 60}:{duration_seconds % 60:02d}"
    
    # Extract tension metrics
    metrics_history = conversation_data.get('metrics_history', [])
    avg_tension = 0
    if metrics_history:
        tensions = [m.get('metrics', {}).get('tension', 0) for m in metrics_history]
        avg_tension = sum(tensions) / len(tensions) if tensions else 0
    
    # Generate intelligent summary
    summary = generate_session_summary(
        transcript=transcript,
        avg_tension=avg_tension,
        suggestions=latest_suggestions[:3],
        total_words=total_words,
        duration_seconds=duration_seconds
    )
    
    # Generate HTML
    html = generate_quick_analysis_html(
        session_id=session_id,
        suggestions=latest_suggestions[:5],  # Top 5
        questions=latest_questions[:5],  # Top 5
        conversation_summary=conversation_summary,
        stats={
            'total_words': total_words,
            'utterances': utterance_count,
            'duration': duration
        },
        summary=summary
    )
    
    logger.info(f"✅ Quick analysis generated for {session_id}")
    
    return HTMLResponse(content=html)


@app.get("/conversation/report/{session_id}", response_class=HTMLResponse)
async def get_analysis_report(session_id: str):
    """Generate beautiful HTML report for analyzed conversation"""
    import glob
    import markdown
    
    # Find analysis file
    analysis_files = glob.glob(str(conversation_logger.logs_dir / f"*{session_id}*_analysis.json"))
    if not analysis_files:
        return HTMLResponse(
            content=generate_error_html("Analysis not found", "No analysis available for this session. Run /conversation/analyze/latest first."),
            status_code=404
        )
    
    # Load analysis
    with open(analysis_files[0], 'r') as f:
        analysis = json.load(f)
    
    # Generate beautiful HTML report
    html = generate_analysis_html(analysis)
    
    return HTMLResponse(content=html)


@app.get("/dashboard", response_class=HTMLResponse)
async def get_dashboard():
    """Generate beautiful dashboard with all interview sessions and metrics"""
    logger.info("📊 Generating dashboard...")
    
    # Parse all conversations
    conversations = parse_conversations(str(conversation_logger.logs_dir))
    
    # Generate HTML
    html = generate_dashboard_html(conversations)
    
    logger.info(f"✅ Dashboard generated with {len(conversations)} sessions")
    
    return HTMLResponse(content=html)


@app.websocket("/ws/audio")
async def websocket_audio(websocket: WebSocket):
    """
    Receive audio frames from Quest 3 microphone
    Expected: 16kHz PCM or Opus frames
    """
    client_ip = websocket.client.host if websocket.client else "unknown"
    logger.info(f"🔌 AUDIO WebSocket connection attempt from {client_ip}")
    await websocket.accept()
    logger.info(f"✅ AUDIO WebSocket CONNECTED from {client_ip}")

    try:
        while True:
            # Receive binary audio data
            data = await websocket.receive_bytes()

            # Forward to Ingress Agent via queue
            await audio_queue.put({
                "timestamp": datetime.now().isoformat(),
                "audio_data": data,
                "sample_rate": 16000
            })

    except WebSocketDisconnect:
        logger.info(f"✗ AUDIO WebSocket disconnected from {client_ip}")
    except Exception as e:
        logger.error(f"✗ AUDIO WebSocket error from {client_ip}: {e}")
        await websocket.close()


@app.websocket("/ws/hud")
async def websocket_hud(websocket: WebSocket):
    """
    Send HUD updates to Quest 3 display
    Sends compact JSON every 1-2 seconds
    """
    client_ip = websocket.client.host if websocket.client else "unknown"
    logger.info(f"🔌 HUD WebSocket connection attempt from {client_ip}")

    try:
        await websocket.accept()
        hud_subscribers.add(websocket)
        logger.info(f"✅✅✅ HUD WebSocket CONNECTED from {client_ip}! Total subscribers: {len(hud_subscribers)} ✅✅✅")
        logger.info(f"📊 HUD will now receive real-time metric updates every 1.5 seconds!")
    except Exception as e:
        logger.error(f"❌ Failed to accept HUD WebSocket from {client_ip}: {e}")
        return

    try:
        while True:
            # Keep connection alive
            await asyncio.sleep(1)

    except WebSocketDisconnect:
        hud_subscribers.discard(websocket)
        logger.info(f"✗ HUD WebSocket disconnected from {client_ip} ({len(hud_subscribers)} subscribers remaining)")
    except Exception as e:
        logger.error(f"✗ HUD WebSocket error from {client_ip}: {e}", exc_info=True)
        hud_subscribers.discard(websocket)


async def hud_broadcaster():
    """
    Background task to broadcast HUD updates to all subscribers
    """
    logger.info("🚀 HUD broadcaster task STARTED")
    while True:
        try:
            # Wait for HUD data from Broadcaster Agent
            logger.debug(f"⏳ Waiting for data from queue (queue size: {hud_data_queue.qsize()})")
            hud_data = await hud_data_queue.get()
            logger.info(f"✅ Received data from queue: {json.dumps(hud_data)[:200]}...")

            # Update session metrics if available
            session_id = hud_data.get("session_id")
            if session_id and session_id in active_sessions:
                session = active_sessions[session_id]
                session["metrics"]["pace_history"].append(hud_data["pace_wpm"])
                session["metrics"]["tension_history"].append(hud_data["tension"])
                session["metrics"]["trigger_counts"].append(hud_data["trigger_rate_per_min"])

            # Broadcast to all connected HUD clients
            message = json.dumps(hud_data)

            # Debug: Log what we're broadcasting
            logger.info(f"📡 Broadcasting to {len(hud_subscribers)} subscribers: Pace={hud_data.get('pace_wpm', 0):.0f} WPM, Tension={hud_data.get('tension', 0):.2f}, Fillers={int(hud_data.get('trigger_rate_per_min', 0))}, Pauses={int(hud_data.get('pause_ratio', 0))}")

            if len(hud_subscribers) == 0:
                logger.warning("⚠️ NO SUBSCRIBERS - Data ready but no clients connected to receive it!")

            disconnected = set()
            for ws in hud_subscribers:
                try:
                    await ws.send_text(message)
                    logger.debug(f"✓ Sent to subscriber {id(ws)}")
                except Exception as e:
                    logger.error(f"Failed to send to subscriber: {e}")
                    disconnected.add(ws)

            # Remove disconnected clients
            hud_subscribers.difference_update(disconnected)

        except Exception as e:
            logger.error(f"✗ HUD broadcaster error: {e}", exc_info=True)
            await asyncio.sleep(0.1)


async def delegate_to_asi_one(session_id: str):
    """
    Optional: Use ASI:One to orchestrate parallel agent execution
    Creates an execution plan for the multi-agent pipeline
    """
    asi_api_key = os.getenv("ASI_API_KEY")
    if not asi_api_key:
        return

    try:
        async with aiohttp.ClientSession() as session:
            # Create orchestration plan
            plan = {
                "session_id": session_id,
                "workflow": {
                    "name": "speech_coaching_pipeline",
                    "phases": [
                        {
                            "name": "parallel_analysis",
                            "type": "parallel",
                            "agents": ["stt_agent", "feature_agent", "trigger_agent"]
                        },
                        {
                            "name": "tension_calculation",
                            "type": "sequential",
                            "agents": ["tension_agent"]
                        },
                        {
                            "name": "coaching_delivery",
                            "type": "sequential",
                            "agents": ["coach_agent", "broadcaster_agent"]
                        }
                    ]
                },
                "timeout": 300
            }
            
            # Note: ASI:One API endpoint may vary - adjust as needed
            async with session.post(
                "https://api.asi1.ai/v1/orchestrate",
                json=plan,
                headers={"Authorization": f"Bearer {asi_api_key}"},
                timeout=aiohttp.ClientTimeout(total=10)
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    plan_id = data.get("plan_id", "unknown")
                    logger.info(f"✓ ASI:One orchestration started for session {session_id}: {plan_id}")
                else:
                    logger.warning(
                        f"ASI:One orchestration failed for session {session_id}: "
                        f"HTTP {resp.status}"
                    )
                    
    except asyncio.TimeoutError:
        logger.error(f"ASI:One orchestration timeout for session {session_id}")
    except Exception as e:
        logger.error(
            f"ASI:One orchestration error for session {session_id}: "
            f"{type(e).__name__}: {str(e)}"
        )


# Endpoint for agents to push HUD data
@app.post("/internal/hud_update")
async def receive_hud_update(update: HUDUpdate):
    """
    Internal endpoint for Broadcaster Agent to push HUD updates
    """
    await hud_data_queue.put(update.dict())
    return {"status": "queued"}


# Endpoint for agents to fetch audio
@app.get("/internal/audio_queue")
async def get_audio_frame():
    """
    Internal endpoint for Ingress Agent to fetch audio frames
    """
    try:
        frame = await asyncio.wait_for(audio_queue.get(), timeout=0.1)
        return frame
    except asyncio.TimeoutError:
        return None


def generate_analysis_html(analysis: Dict) -> str:
    """Generate beautiful HTML report from Claude analysis"""
    
    import markdown
    
    session_id = analysis.get("session_id", "unknown")
    analyzed_at = analysis.get("analyzed_at", "")
    analysis_text = analysis.get("analysis_text", "")
    scores = analysis.get("scores", {})
    metadata = analysis.get("metadata", {})
    
    # Convert markdown to HTML
    analysis_html = markdown.markdown(analysis_text, extensions=['extra', 'codehilite'])
    
    # Calculate overall score color
    overall_score = scores.get("overall", 0)
    score_color = "#10b981" if overall_score >= 35 else ("#f59e0b" if overall_score >= 25 else "#ef4444")
    
    html = f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Interview Analysis Report - {session_id}</title>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'SF Pro Display', 'Segoe UI', Roboto, sans-serif;
            background: linear-gradient(135deg, #3b82f6 0%, #1e40af 100%);
            min-height: 100vh;
            padding: 40px 20px;
            line-height: 1.6;
            color: #1f2937;
        }}
        
        .container {{
            max-width: 1000px;
            margin: 0 auto;
            background: white;
            border-radius: 24px;
            box-shadow: 0 25px 50px -12px rgba(0, 0, 0, 0.25);
            overflow: hidden;
        }}
        
        .header {{
            background: linear-gradient(135deg, #3b82f6 0%, #1e40af 100%);
            color: white;
            padding: 60px 40px;
            text-align: center;
        }}
        
        .header h1 {{
            font-size: 42px;
            font-weight: 700;
            margin-bottom: 12px;
            letter-spacing: -0.5px;
        }}
        
        .header .subtitle {{
            font-size: 18px;
            opacity: 0.9;
            font-weight: 500;
        }}
        
        .header .session-info {{
            margin-top: 20px;
            padding-top: 20px;
            border-top: 1px solid rgba(255, 255, 255, 0.2);
            font-size: 14px;
            opacity: 0.8;
        }}
        
        .score-card {{
            background: linear-gradient(135deg, {score_color}20 0%, {score_color}10 100%);
            border-left: 4px solid {score_color};
            padding: 30px;
            margin: 40px;
            border-radius: 12px;
        }}
        
        .score-big {{
            font-size: 72px;
            font-weight: 800;
            color: {score_color};
            text-align: center;
            margin-bottom: 10px;
        }}
        
        .score-label {{
            text-align: center;
            color: #6b7280;
            font-size: 16px;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 1px;
        }}
        
        .content {{
            padding: 40px;
        }}
        
        .content h2 {{
            color: #111827;
            font-size: 28px;
            font-weight: 700;
            margin-top: 40px;
            margin-bottom: 20px;
            padding-bottom: 12px;
            border-bottom: 3px solid #3b82f6;
        }}
        
        .content h3 {{
            color: #374151;
            font-size: 20px;
            font-weight: 600;
            margin-top: 24px;
            margin-bottom: 12px;
        }}
        
        .content p {{
            margin-bottom: 16px;
            color: #4b5563;
            font-size: 16px;
        }}
        
        .content ul {{
            margin-left: 24px;
            margin-bottom: 20px;
        }}
        
        .content li {{
            margin-bottom: 12px;
            color: #4b5563;
            font-size: 16px;
            line-height: 1.7;
        }}
        
        .content strong {{
            color: #111827;
            font-weight: 600;
        }}
        
        .content em {{
            color: #6b7280;
            font-style: italic;
        }}
        
        .content code {{
            background: #f3f4f6;
            padding: 2px 6px;
            border-radius: 4px;
            font-family: 'SF Mono', Monaco, monospace;
            font-size: 14px;
            color: #ef4444;
        }}
        
        .content blockquote {{
            border-left: 4px solid #3b82f6;
            padding-left: 20px;
            margin: 20px 0;
            color: #6b7280;
            font-style: italic;
        }}
        
        .metadata {{
            background: #f9fafb;
            padding: 24px;
            margin: 40px;
            border-radius: 12px;
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
        }}
        
        .metadata-item {{
            text-align: center;
        }}
        
        .metadata-label {{
            font-size: 12px;
            text-transform: uppercase;
            letter-spacing: 1px;
            color: #9ca3af;
            font-weight: 600;
            margin-bottom: 8px;
        }}
        
        .metadata-value {{
            font-size: 24px;
            font-weight: 700;
            color: #111827;
        }}
        
        .footer {{
            background: #f9fafb;
            padding: 30px;
            text-align: center;
            color: #6b7280;
            font-size: 14px;
        }}
        
        .print-button {{
            background: #3b82f6;
            color: white;
            border: none;
            padding: 12px 32px;
            border-radius: 8px;
            font-size: 16px;
            font-weight: 600;
            cursor: pointer;
            margin: 20px;
            transition: all 0.2s;
        }}
        
        .print-button:hover {{
            background: #5a67d8;
            transform: translateY(-2px);
            box-shadow: 0 4px 12px rgba(102, 126, 234, 0.4);
        }}
        
        @media print {{
            body {{
                background: white;
                padding: 0;
            }}
            .container {{
                box-shadow: none;
            }}
            .print-button {{
                display: none;
            }}
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🎯 Interview Analysis Report</h1>
            <div class="subtitle">AI-Powered Performance Review</div>
            <div class="session-info">
                Session: {session_id}<br>
                Analyzed: {datetime.fromisoformat(analyzed_at).strftime('%B %d, %Y at %I:%M %p') if analyzed_at else 'N/A'}
            </div>
        </div>
        
        <div class="score-card">
            <div class="score-big">{overall_score}/50</div>
            <div class="score-label">Overall Performance Score</div>
        </div>
        
        <div class="metadata">
            <div class="metadata-item">
                <div class="metadata-label">Utterances</div>
                <div class="metadata-value">{metadata.get('utterance_count', 0)}</div>
            </div>
            <div class="metadata-item">
                <div class="metadata-label">Total Words</div>
                <div class="metadata-value">{metadata.get('total_words', 0)}</div>
            </div>
            <div class="metadata-item">
                <div class="metadata-label">Duration</div>
                <div class="metadata-value">{metadata.get('duration', '0:00')}</div>
            </div>
        </div>
        
        <div class="content">
            {analysis_html}
        </div>
        
        <div class="footer">
            <button class="print-button" onclick="window.print()">📄 Print Report</button>
            <p>Generated by InterViwe-AR AI • Powered by Claude 3.7 Sonnet</p>
            <p style="margin-top: 10px; font-size: 12px;">
                This analysis is AI-generated and should be used as guidance only.
            </p>
        </div>
    </div>
</body>
</html>
"""
    
    return html


def generate_session_summary(transcript: list, avg_tension: float, suggestions: list, total_words: int, duration_seconds: int) -> str:
    """Generate an intelligent summary of the session"""
    
    # Analyze tension level
    tension_pct = int(avg_tension * 100)
    if tension_pct < 40:
        tension_desc = "relaxed and composed"
        tension_emoji = "😌"
    elif tension_pct < 60:
        tension_desc = "moderately engaged with balanced energy"
        tension_emoji = "🎯"
    else:
        tension_desc = "highly engaged with notable stress indicators"
        tension_emoji = "😰"
    
    # Analyze duration
    duration_min = duration_seconds // 60
    if duration_min < 2:
        duration_desc = "brief"
    elif duration_min < 10:
        duration_desc = "moderate-length"
    else:
        duration_desc = "extended"
    
    # Get conversation topics/themes (simple keyword extraction)
    all_text = " ".join([utt.get('text', '') for utt in transcript]).lower()
    
    # Common interview themes
    themes = []
    if any(word in all_text for word in ['problem', 'solve', 'challenge', 'issue']):
        themes.append("problem-solving")
    if any(word in all_text for word in ['team', 'collaborate', 'together', 'group']):
        themes.append("teamwork")
    if any(word in all_text for word in ['project', 'build', 'develop', 'create']):
        themes.append("project work")
    if any(word in all_text for word in ['stress', 'pressure', 'deadline', 'urgent']):
        themes.append("handling pressure")
    if any(word in all_text for word in ['learn', 'improve', 'growth', 'develop']):
        themes.append("learning & growth")
    
    theme_text = ", ".join(themes) if themes else "general discussion"
    
    # Incorporate AI suggestions
    suggestion_text = ""
    if suggestions:
        if len(suggestions) == 1:
            suggestion_text = f" The AI coach suggested to {suggestions[0].lower()}."
        else:
            suggestion_text = f" Key coaching points included: {suggestions[0].lower()} and {suggestions[1].lower()}."
    
    # Build summary
    summary = f"{tension_emoji} This {duration_desc} session covered {theme_text} over {duration_min} minutes with {total_words} words exchanged. "
    summary += f"The speaker appeared {tension_desc} throughout (tension: {tension_pct}%)."
    summary += suggestion_text
    
    return summary


def generate_quick_analysis_html(session_id: str, suggestions: list, questions: list, conversation_summary: list, stats: dict, summary: str = "") -> str:
    """Generate quick analysis HTML with suggestions, questions, and summary"""
    
    # Format suggestions
    suggestions_html = ""
    if suggestions:
        for i, sug in enumerate(suggestions, 1):
            suggestions_html += f"""
            <div class="suggestion-item">
                <div class="suggestion-number">{i}</div>
                <div class="suggestion-text">{sug}</div>
            </div>
            """
    else:
        suggestions_html = "<p class='empty-message'>No AI suggestions generated for this session.</p>"
    
    # Format questions
    questions_html = ""
    if questions:
        for i, q in enumerate(questions, 1):
            questions_html += f"""
            <div class="question-item">
                <div class="question-number">{i}</div>
                <div class="question-text">{q}</div>
            </div>
            """
    else:
        questions_html = "<p class='empty-message'>No follow-up questions generated for this session.</p>"
    
    # Format conversation
    conversation_html = ""
    for line in conversation_summary:
        conversation_html += f"<div class='transcript-line'>{line}</div>\n"
    
    if not conversation_html:
        conversation_html = "<p class='empty-message'>No conversation recorded for this session.</p>"
    
    html = f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Session Analysis - {session_id}</title>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'SF Pro Display', 'Segoe UI', Roboto, sans-serif;
            background: linear-gradient(135deg, #3b82f6 0%, #1e40af 100%);
            min-height: 100vh;
            padding: 40px 20px;
            color: #1f2937;
        }}
        
        .container {{
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            border-radius: 24px;
            box-shadow: 0 25px 50px -12px rgba(0, 0, 0, 0.25);
            overflow: hidden;
        }}
        
        .header {{
            background: linear-gradient(135deg, #3b82f6 0%, #1e40af 100%);
            color: white;
            padding: 48px 40px;
            text-align: center;
        }}
        
        .header h1 {{
            font-size: 36px;
            font-weight: 700;
            margin-bottom: 12px;
        }}
        
        .header .session-id {{
            font-family: 'SF Mono', Monaco, monospace;
            font-size: 14px;
            opacity: 0.9;
            background: rgba(255, 255, 255, 0.2);
            padding: 8px 16px;
            border-radius: 8px;
            display: inline-block;
            margin-top: 8px;
        }}
        
        .stats-bar {{
            display: flex;
            justify-content: space-around;
            padding: 24px;
            background: #f9fafb;
            border-bottom: 1px solid #e5e7eb;
        }}
        
        .stat {{
            text-align: center;
        }}
        
        .stat-value {{
            font-size: 28px;
            font-weight: 700;
            color: #111827;
        }}
        
        .stat-label {{
            font-size: 12px;
            color: #6b7280;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            margin-top: 4px;
            font-weight: 600;
        }}
        
        .content {{
            padding: 40px;
        }}
        
        .section {{
            margin-bottom: 48px;
        }}
        
        .section-header {{
            display: flex;
            align-items: center;
            margin-bottom: 24px;
            padding-bottom: 12px;
            border-bottom: 3px solid #3b82f6;
        }}
        
        .section-icon {{
            font-size: 32px;
            margin-right: 12px;
        }}
        
        .section-title {{
            font-size: 24px;
            font-weight: 700;
            color: #111827;
        }}
        
        .suggestion-item, .question-item {{
            display: flex;
            align-items: flex-start;
            padding: 16px;
            margin-bottom: 12px;
            background: #f9fafb;
            border-radius: 12px;
            border-left: 4px solid #3b82f6;
            transition: all 0.2s;
        }}
        
        .suggestion-item:hover, .question-item:hover {{
            background: #f3f4f6;
            transform: translateX(4px);
        }}
        
        .suggestion-number, .question-number {{
            background: linear-gradient(135deg, #3b82f6 0%, #1e40af 100%);
            color: white;
            width: 32px;
            height: 32px;
            border-radius: 8px;
            display: flex;
            align-items: center;
            justify-content: center;
            font-weight: 700;
            font-size: 14px;
            flex-shrink: 0;
            margin-right: 16px;
        }}
        
        .suggestion-text, .question-text {{
            flex: 1;
            font-size: 16px;
            line-height: 1.6;
            color: #374151;
        }}
        
        .question-item {{
            border-left-color: #10b981;
        }}
        
        .question-number {{
            background: linear-gradient(135deg, #10b981 0%, #059669 100%);
        }}
        
        .transcript-box {{
            background: #1f2937;
            color: #e5e7eb;
            padding: 24px;
            border-radius: 12px;
            font-family: 'SF Mono', Monaco, monospace;
            font-size: 14px;
            line-height: 1.8;
            max-height: 500px;
            overflow-y: auto;
        }}
        
        .transcript-line {{
            margin-bottom: 12px;
            padding: 8px;
            border-radius: 4px;
            transition: background 0.2s;
        }}
        
        .transcript-line:hover {{
            background: rgba(255, 255, 255, 0.05);
        }}
        
        .empty-message {{
            text-align: center;
            padding: 40px;
            color: #9ca3af;
            font-size: 16px;
        }}
        
        .actions {{
            display: flex;
            gap: 16px;
            padding: 32px 40px;
            background: #f9fafb;
            border-top: 1px solid #e5e7eb;
        }}
        
        .btn {{
            flex: 1;
            padding: 14px 24px;
            border-radius: 10px;
            text-decoration: none;
            text-align: center;
            font-weight: 600;
            font-size: 15px;
            transition: all 0.2s;
            cursor: pointer;
        }}
        
        .btn-primary {{
            background: linear-gradient(135deg, #3b82f6 0%, #1e40af 100%);
            color: white;
        }}
        
        .btn-primary:hover {{
            transform: translateY(-2px);
            box-shadow: 0 8px 20px rgba(102, 126, 234, 0.4);
        }}
        
        .btn-outline {{
            background: white;
            color: #3b82f6;
            border: 2px solid #3b82f6;
        }}
        
        .btn-outline:hover {{
            background: #3b82f6;
            color: white;
        }}
        
        .summary-box {{
            background: linear-gradient(135deg, #3b82f610 0%, #1e40af10 100%);
            border-left: 4px solid #3b82f6;
            padding: 24px 32px;
            margin: 32px 40px;
            border-radius: 12px;
            font-size: 16px;
            line-height: 1.8;
            color: #374151;
        }}
        
        .summary-box strong {{
            color: #111827;
            font-weight: 600;
        }}
        
        .transcript-toggle {{
            text-align: center;
            margin: 32px 40px;
        }}
        
        .toggle-btn {{
            background: linear-gradient(135deg, #3b82f6 0%, #1e40af 100%);
            color: white;
            border: none;
            padding: 14px 32px;
            border-radius: 10px;
            font-size: 16px;
            font-weight: 600;
            cursor: pointer;
            transition: all 0.2s;
            box-shadow: 0 4px 12px rgba(102, 126, 234, 0.3);
        }}
        
        .toggle-btn:hover {{
            transform: translateY(-2px);
            box-shadow: 0 8px 20px rgba(102, 126, 234, 0.4);
        }}
        
        .transcript-content {{
            display: none;
            margin: 0 40px 40px;
            animation: slideDown 0.3s ease-out;
        }}
        
        .transcript-content.show {{
            display: block;
        }}
        
        @keyframes slideDown {{
            from {{
                opacity: 0;
                transform: translateY(-10px);
            }}
            to {{
                opacity: 1;
                transform: translateY(0);
            }}
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>📊 Session Analysis</h1>
            <div class="session-id">{session_id}</div>
        </div>
        
        <div class="stats-bar">
            <div class="stat">
                <div class="stat-value">{stats.get('total_words', 0)}</div>
                <div class="stat-label">Words</div>
            </div>
            <div class="stat">
                <div class="stat-value">{stats.get('utterances', 0)}</div>
                <div class="stat-label">Utterances</div>
            </div>
            <div class="stat">
                <div class="stat-value">{stats.get('duration', '0:00')}</div>
                <div class="stat-label">Duration</div>
            </div>
        </div>
        
        {"<div class='summary-box'><strong>📋 Session Summary:</strong> " + summary + "</div>" if summary else ""}
        
        <div class="content">
            <!-- Suggestions Section -->
            <div class="section">
                <div class="section-header">
                    <div class="section-icon">💡</div>
                    <div class="section-title">AI Suggestions</div>
                </div>
                {suggestions_html}
            </div>
            
            <!-- Questions Section -->
            <div class="section">
                <div class="section-header">
                    <div class="section-icon">❓</div>
                    <div class="section-title">Next Questions</div>
                </div>
                {questions_html}
            </div>
        </div>
        
        <!-- Transcript Toggle Button -->
        <div class="transcript-toggle">
            <button class="toggle-btn" onclick="toggleTranscript()">
                📝 Show Transcription
            </button>
        </div>
        
        <!-- Hidden Transcript Content -->
        <div class="transcript-content" id="transcriptContent">
            <div class="transcript-box">
                {conversation_html}
            </div>
        </div>
        
        <div class="actions">
            <a href="/dashboard" class="btn btn-outline">← Back to Dashboard</a>
            <a href="/conversation/report/{session_id}" class="btn btn-primary">Get Full AI Report</a>
        </div>
    </div>
    
    <script>
        function toggleTranscript() {{
            const content = document.getElementById('transcriptContent');
            const button = document.querySelector('.toggle-btn');
            
            if (content.classList.contains('show')) {{
                content.classList.remove('show');
                button.textContent = '📝 Show Transcription';
            }} else {{
                content.classList.add('show');
                button.textContent = '📝 Hide Transcription';
            }}
        }}
    </script>
</body>
</html>
"""
    
    return html


def generate_error_html(title: str, message: str) -> str:
    """Generate error page"""
    return f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
            display: flex;
            align-items: center;
            justify-content: center;
            min-height: 100vh;
            background: linear-gradient(135deg, #3b82f6 0%, #1e40af 100%);
            color: white;
            text-align: center;
            padding: 20px;
        }}
        .error-box {{
            background: rgba(255, 255, 255, 0.1);
            backdrop-filter: blur(10px);
            padding: 60px 40px;
            border-radius: 24px;
            max-width: 600px;
        }}
        h1 {{
            font-size: 48px;
            margin-bottom: 20px;
        }}
        p {{
            font-size: 18px;
            opacity: 0.9;
        }}
    </style>
</head>
<body>
    <div class="error-box">
        <h1>⚠️ {title}</h1>
        <p>{message}</p>
    </div>
</body>
</html>
"""


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))

    # Check if SSL certificates are available
    ssl_cert = os.getenv("SSL_CERT_PATH", "/app/cert.pem")
    ssl_key = os.getenv("SSL_KEY_PATH", "/app/key.pem")

    use_ssl = os.path.exists(ssl_cert) and os.path.exists(ssl_key)

    if use_ssl:
        logger.info(f"✓ Starting gateway with SSL on port {port}")
        uvicorn.run(
            app,
            host="0.0.0.0",
            port=port,
            ssl_certfile=ssl_cert,
            ssl_keyfile=ssl_key,
            log_level=log_level.lower()
        )
    else:
        logger.info(f"✓ Starting gateway without SSL on port {port}")
        uvicorn.run(
            app,
            host="0.0.0.0",
            port=port,
            log_level=log_level.lower()
        )
