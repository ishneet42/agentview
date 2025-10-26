"""
Interview Analyzer - Uses Claude AI to generate comprehensive interview analysis
"""
import os
import json
import logging
from typing import Dict, List, Optional
from datetime import datetime
from anthropic import Anthropic

logger = logging.getLogger(__name__)

class InterviewAnalyzer:
    """Analyzes completed interviews using Claude AI"""
    
    def __init__(self):
        self.api_key = os.getenv("ANTHROPIC_API_KEY", "")
        if self.api_key:
            self.client = Anthropic(api_key=self.api_key)
            logger.info("✓ Claude AI analyzer initialized")
        else:
            self.client = None
            logger.warning("⚠️ ANTHROPIC_API_KEY not set - analyzer disabled")
    
    async def analyze_conversation(self, conversation_data: Dict) -> Dict:
        """
        Analyze a complete conversation using Claude AI
        
        Args:
            conversation_data: Full conversation JSON with transcript, metrics, etc.
        
        Returns:
            Dict with comprehensive analysis including:
            - Overall performance summary
            - Strengths and weaknesses
            - Detailed suggestions
            - Communication patterns
            - Score breakdown
        """
        if not self.client:
            return {
                "error": "Claude AI not configured",
                "message": "Set ANTHROPIC_API_KEY in .env to enable analysis"
            }
        
        try:
            # Build comprehensive prompt
            prompt = self._build_analysis_prompt(conversation_data)
            
            logger.info("🤖 Sending conversation to Claude for analysis...")
            
            # Call Claude API
            message = self.client.messages.create(
                model="claude-3-7-sonnet-20250219",  # Claude 3.7 Sonnet (latest)
                max_tokens=4000,  # Allow comprehensive analysis
                temperature=0.7,
                messages=[
                    {
                        "role": "user",
                        "content": prompt
                    }
                ]
            )
            
            # Parse response
            analysis_text = message.content[0].text
            
            logger.info("✅ Claude analysis complete")
            
            # Structure the analysis
            analysis = self._parse_analysis(analysis_text, conversation_data)
            
            return analysis
            
        except Exception as e:
            logger.error(f"❌ Claude analysis failed: {e}")
            return {
                "error": str(e),
                "message": "Failed to analyze conversation"
            }
    
    def _build_analysis_prompt(self, data: Dict) -> str:
        """Build comprehensive prompt for Claude"""
        
        # Extract key data
        transcript = data.get("transcript", [])
        metrics = data.get("metrics_history", [])
        ai_suggestions = data.get("ai_suggestions", [])
        session_id = data.get("session_id", "unknown")
        duration = self._calculate_duration(data)
        
        # Build full transcript text
        full_text = "\n".join([
            f"[{self._format_timestamp(utt.get('time_offset', 0))}] {utt.get('text', '')}"
            for utt in transcript
        ])
        
        # Calculate statistics
        total_words = sum(utt.get("word_count", 0) for utt in transcript)
        utterance_count = len(transcript)
        
        # Get final metrics
        final_metrics = metrics[-1]["metrics"] if metrics else {}
        
        prompt = f"""You are an expert interview coach analyzing a completed interview session.

# Interview Session: {session_id}

## Session Statistics
- Duration: {duration}
- Total utterances: {utterance_count}
- Total words spoken: {total_words}
- Average pace: {final_metrics.get('pace_wpm', 0):.0f} WPM
- Average tension: {final_metrics.get('tension', 0)*100:.0f}%
- Filler words detected: {final_metrics.get('trigger_rate_per_min', 0):.0f}
- Pauses (>2s): {final_metrics.get('pause_ratio', 0):.0f}

## Full Transcript
{full_text}

## Real-time AI Suggestions (during interview)
{self._format_suggestions(ai_suggestions)}

---

# Your Task: Comprehensive Interview Analysis

Please provide a detailed, actionable analysis in the following structure:

## 1. EXECUTIVE SUMMARY (2-3 sentences)
Brief overall assessment of the interview performance.

## 2. PERFORMANCE SCORES (out of 10)
- Communication Clarity: X/10
- Confidence Level: X/10
- Pacing & Flow: X/10
- Content Quality: X/10
- Professional Presence: X/10
- **OVERALL SCORE: XX/50**

## 3. KEY STRENGTHS (3-5 bullet points)
What the candidate did exceptionally well.

## 4. AREAS FOR IMPROVEMENT (3-5 bullet points)
Specific weaknesses with concrete examples from transcript.

## 5. COMMUNICATION PATTERNS
- Speaking pace analysis (too fast/slow/optimal?)
- Pause usage (effective or awkward?)
- Filler word frequency (um, uh, like, etc.)
- Sentence structure and coherence

## 6. DETAILED RECOMMENDATIONS (5-10 actionable suggestions)
Specific, tactical advice to improve future performance.

## 7. STANDOUT MOMENTS
Quote 2-3 specific phrases/sentences that were particularly effective or problematic.

## 8. NEXT STEPS
3-5 concrete action items to practice before the next interview.

---

Be thorough, honest, and constructive. Use specific examples from the transcript. Format with markdown for readability.
"""
        
        return prompt
    
    def _parse_analysis(self, analysis_text: str, original_data: Dict) -> Dict:
        """Parse Claude's response into structured format"""
        
        # Extract scores using simple parsing
        scores = self._extract_scores(analysis_text)
        
        return {
            "session_id": original_data.get("session_id"),
            "analyzed_at": datetime.now().isoformat(),
            "analysis_text": analysis_text,  # Full markdown analysis
            "scores": scores,
            "metadata": {
                "utterance_count": len(original_data.get("transcript", [])),
                "total_words": sum(u.get("word_count", 0) for u in original_data.get("transcript", [])),
                "duration": self._calculate_duration(original_data),
                "model": "claude-3-7-sonnet-20250219"
            }
        }
    
    def _extract_scores(self, text: str) -> Dict:
        """Extract numeric scores from analysis text"""
        scores = {}
        
        # Look for score patterns like "Communication Clarity: 8/10"
        import re
        patterns = [
            r"Communication Clarity:\s*(\d+)/10",
            r"Confidence Level:\s*(\d+)/10",
            r"Pacing & Flow:\s*(\d+)/10",
            r"Content Quality:\s*(\d+)/10",
            r"Professional Presence:\s*(\d+)/10",
            r"OVERALL SCORE:\s*(\d+)/50"
        ]
        
        score_names = [
            "communication_clarity",
            "confidence_level",
            "pacing_flow",
            "content_quality",
            "professional_presence",
            "overall"
        ]
        
        for pattern, name in zip(patterns, score_names):
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                scores[name] = int(match.group(1))
        
        return scores
    
    def _calculate_duration(self, data: Dict) -> str:
        """Calculate session duration"""
        transcript = data.get("transcript", [])
        if not transcript:
            return "0:00"
        
        start_time = transcript[0].get("timestamp", 0)
        end_time = transcript[-1].get("timestamp", 0)
        duration_seconds = int(end_time - start_time)
        
        minutes = duration_seconds // 60
        seconds = duration_seconds % 60
        
        return f"{minutes}:{seconds:02d}"
    
    def _format_timestamp(self, offset: float) -> str:
        """Format timestamp as MM:SS"""
        minutes = int(offset // 60)
        seconds = int(offset % 60)
        return f"{minutes}:{seconds:02d}"
    
    def _format_suggestions(self, suggestions: List[Dict]) -> str:
        """Format AI suggestions list"""
        if not suggestions:
            return "No real-time suggestions recorded."
        
        formatted = []
        for i, sug in enumerate(suggestions, 1):
            formatted.append(
                f"{i}. {sug.get('suggestion', 'N/A')} → "
                f"Question: {sug.get('next_question', 'N/A')}"
            )
        
        return "\n".join(formatted)


# Singleton instance
_analyzer = None

def get_analyzer() -> InterviewAnalyzer:
    """Get or create analyzer instance"""
    global _analyzer
    if _analyzer is None:
        _analyzer = InterviewAnalyzer()
    return _analyzer
