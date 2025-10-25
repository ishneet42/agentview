"""
FastAPI Gateway for Recurte NeuroLens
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
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv

from storage import StorageManager
from groq_stt import get_groq_stt
from conversation_logger import ConversationLogger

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
    title="Recurte NeuroLens Gateway",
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
            # Get audio from queue
            audio_chunk = await audio_queue.get()
            pcm_data = audio_chunk["audio_data"]
            
            # Process with Groq Whisper (ultra-fast!)
            result = await groq_stt.process_chunk(pcm_data)
            
            if result and result["text"]:
                text = result["text"]
                word_count = result["word_count"]
                audio_duration = result.get("duration", 0)  # Get actual audio duration
                current_time = time.time()
                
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
                
                # Detect filler words in FULL conversation
                full_text = " ".join(conversation_history)
                fillers = ["um", "uh", "like", "you know", "sort of", "kind of"]
                total_fillers = sum(full_text.lower().count(f) for f in fillers)
                if total_time > 0:
                    current_metrics["trigger_rate_per_min"] = (total_fillers / total_time) * 60
                
                # Calculate tension from overall performance
                ideal_pace = 130
                pace_deviation = abs(current_metrics["pace_wpm"] - ideal_pace) / ideal_pace
                tension = 0.3 + (pace_deviation * 0.5)
                tension += (current_metrics["trigger_rate_per_min"] / 20) * 0.2
                current_metrics["tension"] = max(0.0, min(1.0, tension))
                
                # Generate suggestions only if 5+ seconds since last suggestion
                if current_time - last_ai_suggestion >= 5.0:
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
                    
                    if last_suggestions and last_questions:
                        conversation_logger.add_ai_suggestion(
                            suggestion=last_suggestions[0],
                            question=last_questions[0],
                            timestamp=current_time
                        )
                    
                    last_ai_suggestion = current_time
                    logger.info(f"✓ AI suggestion generated (next in 5s)")
                
                # Use cached suggestions (either new or last ones)
                suggestions = last_suggestions
                questions = last_questions
                
                # Send to HUD with new format
                hud_data = {
                    "pace_wpm": current_metrics["pace_wpm"],
                    "tension": current_metrics["tension"],
                    "trigger_rate_per_min": current_metrics["trigger_rate_per_min"],
                    "pause_ratio": current_metrics["pause_ratio"],
                    "suggestions": suggestions,
                    "next_questions": questions
                }
                await hud_data_queue.put(hud_data)
                
                # Log metrics snapshot periodically (every 10 seconds)
                if current_time - last_update >= 10:
                    conversation_logger.add_metrics_snapshot(current_metrics)
                
                # Periodic backup (every 2 minutes)
                if current_time - last_backup >= 120:
                    conversation_logger.save_backup()
                    last_backup = current_time
                
                logger.info(f"✓ Transcribed: '{text[:50]}...' | Pace: {current_metrics['pace_wpm']:.0f} WPM | Fillers: {current_metrics['trigger_rate_per_min']:.0f}/min")
                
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
        logger.info("✓ Gateway started with REAL-TIME MODE - using Groq Whisper STT")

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
        "service": "Recurte NeuroLens Gateway",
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
        "service": "Recurte NeuroLens Gateway",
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


@app.websocket("/ws/audio")
async def websocket_audio(websocket: WebSocket):
    """
    Receive audio frames from Quest 3 microphone
    Expected: 16kHz PCM or Opus frames
    """
    await websocket.accept()
    logger.info("✓ Quest 3 audio stream connected")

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
        logger.info("✗ Quest 3 audio stream disconnected")
    except Exception as e:
        logger.error(f"✗ Audio WebSocket error: {e}")
        await websocket.close()


@app.websocket("/ws/hud")
async def websocket_hud(websocket: WebSocket):
    """
    Send HUD updates to Quest 3 display
    Sends compact JSON every 1-2 seconds
    """
    logger.info(f"🔌 New HUD WebSocket connection attempt from {websocket.client}")
    await websocket.accept()
    hud_subscribers.add(websocket)
    logger.info(f"✅ HUD subscriber connected! Total subscribers: {len(hud_subscribers)}")

    try:
        while True:
            # Keep connection alive
            await asyncio.sleep(1)

    except WebSocketDisconnect:
        hud_subscribers.discard(websocket)
        logger.info(f"✗ HUD subscriber disconnected ({len(hud_subscribers)} remaining)")
    except Exception as e:
        logger.error(f"✗ HUD WebSocket error: {e}", exc_info=True)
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
            logger.info(f"📡 Broadcasting to {len(hud_subscribers)} subscribers: Pace={hud_data.get('pace_wpm', 0)}, Tension={hud_data.get('tension', 0)}, Fillers={hud_data.get('trigger_rate_per_min', 0)}")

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
