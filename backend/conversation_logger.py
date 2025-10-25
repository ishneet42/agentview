"""
Conversation Logger - Saves transcribed conversations with timestamps and metadata
"""
import json
import os
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional
import logging

logger = logging.getLogger(__name__)

class ConversationLogger:
    """Logs conversation transcripts to JSON files"""
    
    def __init__(self, logs_dir: str = "./logs/conversations"):
        self.logs_dir = Path(logs_dir)
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        self.current_session = None
        logger.info(f"✓ Conversation logger initialized - saving to {self.logs_dir}")
    
    def start_session(self, session_id: str):
        """Start a new conversation session"""
        self.current_session = {
            "session_id": session_id,
            "start_time": datetime.now().isoformat(),
            "transcript": [],
            "metrics_history": [],
            "ai_suggestions": [],
            "end_time": None
        }
        logger.info(f"✓ Started logging session: {session_id}")
    
    def add_utterance(self, text: str, timestamp: float, metrics: Optional[Dict] = None):
        """Add a transcribed utterance to the current session"""
        if not self.current_session:
            logger.warning("No active session - utterance not logged")
            return
        
        utterance = {
            "timestamp": timestamp,
            "time_offset": timestamp - self.current_session.get("session_start_timestamp", timestamp),
            "text": text,
            "word_count": len(text.split()),
            "metrics": metrics or {}
        }
        
        self.current_session["transcript"].append(utterance)
        
        # Also track session start timestamp
        if "session_start_timestamp" not in self.current_session:
            self.current_session["session_start_timestamp"] = timestamp
    
    def add_metrics_snapshot(self, metrics: Dict):
        """Add a metrics snapshot (for tracking over time)"""
        if not self.current_session:
            return
        
        snapshot = {
            "timestamp": datetime.now().isoformat(),
            "metrics": metrics.copy()
        }
        self.current_session["metrics_history"].append(snapshot)
    
    def add_ai_suggestion(self, suggestion: str, question: str, timestamp: float):
        """Add AI-generated suggestions/questions"""
        if not self.current_session:
            return
        
        ai_entry = {
            "timestamp": timestamp,
            "suggestion": suggestion,
            "next_question": question
        }
        self.current_session["ai_suggestions"].append(ai_entry)
    
    def end_session(self, final_metrics: Optional[Dict] = None) -> Optional[str]:
        """End session and save to file"""
        if not self.current_session:
            logger.warning("No active session to end")
            return None
        
        self.current_session["end_time"] = datetime.now().isoformat()
        
        if final_metrics:
            self.current_session["final_metrics"] = final_metrics
        
        # Generate filename with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        session_id = self.current_session["session_id"]
        filename = f"session_{session_id}_{timestamp}.json"
        filepath = self.logs_dir / filename
        
        # Save to file
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(self.current_session, f, indent=2, ensure_ascii=False)
            
            logger.info(f"✓ Saved conversation to {filepath}")
            logger.info(f"  - Utterances: {len(self.current_session['transcript'])}")
            logger.info(f"  - Duration: {self._calculate_duration()}")
            
            # Reset session
            session_data = self.current_session.copy()
            self.current_session = None
            
            return str(filepath)
        
        except Exception as e:
            logger.error(f"✗ Failed to save conversation: {e}")
            return None
    
    def _calculate_duration(self) -> str:
        """Calculate session duration"""
        if not self.current_session or not self.current_session["transcript"]:
            return "0:00"
        
        start = self.current_session["session_start_timestamp"]
        end = self.current_session["transcript"][-1]["timestamp"]
        duration_seconds = int(end - start)
        
        minutes = duration_seconds // 60
        seconds = duration_seconds % 60
        
        return f"{minutes}:{seconds:02d}"
    
    def save_backup(self):
        """Save current session as backup (without ending it)"""
        if not self.current_session:
            return
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        session_id = self.current_session["session_id"]
        filename = f"backup_{session_id}_{timestamp}.json"
        filepath = self.logs_dir / filename
        
        try:
            backup_data = self.current_session.copy()
            backup_data["backup_time"] = datetime.now().isoformat()
            
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(backup_data, f, indent=2, ensure_ascii=False)
            
            logger.info(f"✓ Saved backup to {filepath}")
        
        except Exception as e:
            logger.error(f"✗ Failed to save backup: {e}")
    
    def get_full_transcript(self) -> str:
        """Get full conversation as plain text"""
        if not self.current_session or not self.current_session["transcript"]:
            return ""
        
        lines = []
        for utterance in self.current_session["transcript"]:
            offset = utterance.get("time_offset", 0)
            minutes = int(offset // 60)
            seconds = int(offset % 60)
            lines.append(f"[{minutes}:{seconds:02d}] {utterance['text']}")
        
        return "\n".join(lines)
    
    def get_session_summary(self) -> Dict:
        """Get summary of current session"""
        if not self.current_session:
            return {}
        
        return {
            "session_id": self.current_session["session_id"],
            "start_time": self.current_session["start_time"],
            "utterance_count": len(self.current_session["transcript"]),
            "total_words": sum(u["word_count"] for u in self.current_session["transcript"]),
            "duration": self._calculate_duration(),
            "ai_suggestions_count": len(self.current_session.get("ai_suggestions", []))
        }
