"""
Dashboard Generator - Creates beautiful HTML dashboards for interview sessions
"""
import json
import glob
import os
from datetime import datetime
from pathlib import Path
from typing import List, Dict


def generate_dashboard_html(conversations: List[Dict]) -> str:
    """Generate beautiful dashboard HTML with all conversations and metrics"""
    
    # Calculate aggregate stats
    total_sessions = len(conversations)
    total_words = sum(conv.get('total_words', 0) for conv in conversations)
    total_utterances = sum(conv.get('utterance_count', 0) for conv in conversations)
    avg_duration = sum(conv.get('duration_seconds', 0) for conv in conversations) / max(total_sessions, 1)
    
    # Generate session cards HTML
    session_cards_html = ""
    for i, conv in enumerate(conversations, 1):
        session_id = conv.get('session_id', 'Unknown')
        date = conv.get('date', 'Unknown')
        time = conv.get('time', 'Unknown')
        words = conv.get('total_words', 0)
        utterances = conv.get('utterance_count', 0)
        duration = conv.get('duration', '0:00')
        
        # Determine card color based on word count
        if words > 200:
            card_color = "#10b981"  # Green
        elif words > 50:
            card_color = "#f59e0b"  # Yellow
        else:
            card_color = "#6366f1"  # Blue
        
        session_cards_html += f"""
        <div class="session-card" style="border-left-color: {card_color};">
            <div class="session-header">
                <div class="session-number">#{i}</div>
                <div class="session-date">{date} @ {time}</div>
            </div>
            <div class="session-id">{session_id}</div>
            <div class="session-metrics">
                <div class="metric">
                    <div class="metric-value">{words}</div>
                    <div class="metric-label">Words</div>
                </div>
                <div class="metric">
                    <div class="metric-value">{utterances}</div>
                    <div class="metric-label">Utterances</div>
                </div>
                <div class="metric">
                    <div class="metric-value">{duration}</div>
                    <div class="metric-label">Duration</div>
                </div>
            </div>
            <div class="session-actions">
                <a href="/conversation/transcript?session={session_id}" class="btn btn-outline">View Transcript</a>
                <a href="/conversation/analyze/session/{session_id}" class="btn btn-primary">Analyze with AI</a>
            </div>
        </div>
        """
    
    html = f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>InterViwe-AR Interview Dashboard</title>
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
            max-width: 1400px;
            margin: 0 auto;
        }}
        
        .header {{
            text-align: center;
            margin-bottom: 60px;
            color: white;
        }}
        
        .header h1 {{
            font-size: 56px;
            font-weight: 800;
            margin-bottom: 16px;
            text-shadow: 0 2px 20px rgba(0, 0, 0, 0.2);
        }}
        
        .header p {{
            font-size: 20px;
            opacity: 0.95;
            font-weight: 500;
        }}
        
        .stats-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 24px;
            margin-bottom: 48px;
        }}
        
        .stat-card {{
            background: white;
            padding: 32px;
            border-radius: 20px;
            box-shadow: 0 10px 40px rgba(0, 0, 0, 0.1);
            text-align: center;
            transition: transform 0.2s;
        }}
        
        .stat-card:hover {{
            transform: translateY(-5px);
            box-shadow: 0 15px 50px rgba(0, 0, 0, 0.15);
        }}
        
        .stat-value {{
            font-size: 48px;
            font-weight: 800;
            color: #3b82f6;
            margin-bottom: 8px;
        }}
        
        .stat-label {{
            font-size: 16px;
            color: #6b7280;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 1px;
        }}
        
        .section-title {{
            color: white;
            font-size: 32px;
            font-weight: 700;
            margin-bottom: 24px;
            padding-left: 4px;
        }}
        
        .sessions-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(380px, 1fr));
            gap: 24px;
            margin-bottom: 60px;
        }}
        
        .session-card {{
            background: white;
            padding: 28px;
            border-radius: 16px;
            box-shadow: 0 4px 20px rgba(0, 0, 0, 0.08);
            border-left: 4px solid #3b82f6;
            transition: all 0.3s;
        }}
        
        .session-card:hover {{
            transform: translateY(-3px);
            box-shadow: 0 8px 30px rgba(0, 0, 0, 0.12);
        }}
        
        .session-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 12px;
        }}
        
        .session-number {{
            background: linear-gradient(135deg, #3b82f6 0%, #1e40af 100%);
            color: white;
            width: 40px;
            height: 40px;
            border-radius: 10px;
            display: flex;
            align-items: center;
            justify-content: center;
            font-weight: 700;
            font-size: 16px;
        }}
        
        .session-date {{
            font-size: 13px;
            color: #9ca3af;
            font-weight: 600;
        }}
        
        .session-id {{
            font-size: 14px;
            color: #4b5563;
            margin-bottom: 20px;
            font-family: 'SF Mono', Monaco, monospace;
            background: #f3f4f6;
            padding: 8px 12px;
            border-radius: 6px;
        }}
        
        .session-metrics {{
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 16px;
            margin-bottom: 20px;
        }}
        
        .metric {{
            text-align: center;
        }}
        
        .metric-value {{
            font-size: 24px;
            font-weight: 700;
            color: #111827;
            margin-bottom: 4px;
        }}
        
        .metric-label {{
            font-size: 11px;
            color: #9ca3af;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            font-weight: 600;
        }}
        
        .session-actions {{
            display: flex;
            gap: 12px;
            padding-top: 16px;
            border-top: 1px solid #e5e7eb;
        }}
        
        .btn {{
            flex: 1;
            padding: 10px 16px;
            border-radius: 8px;
            text-decoration: none;
            text-align: center;
            font-weight: 600;
            font-size: 13px;
            transition: all 0.2s;
            cursor: pointer;
        }}
        
        .btn-primary {{
            background: linear-gradient(135deg, #3b82f6 0%, #1e40af 100%);
            color: white;
        }}
        
        .btn-primary:hover {{
            transform: scale(1.02);
            box-shadow: 0 4px 12px rgba(102, 126, 234, 0.4);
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
        
        .footer {{
            text-align: center;
            padding: 40px 20px;
            color: white;
            opacity: 0.9;
        }}
        
        .footer p {{
            font-size: 14px;
            margin-bottom: 8px;
        }}
        
        .refresh-btn {{
            display: inline-block;
            margin-top: 20px;
            padding: 12px 32px;
            background: rgba(255, 255, 255, 0.2);
            backdrop-filter: blur(10px);
            color: white;
            border-radius: 10px;
            text-decoration: none;
            font-weight: 600;
            transition: all 0.2s;
        }}
        
        .refresh-btn:hover {{
            background: rgba(255, 255, 255, 0.3);
            transform: translateY(-2px);
        }}
        
        .empty-state {{
            background: white;
            padding: 80px 40px;
            border-radius: 20px;
            text-align: center;
            box-shadow: 0 10px 40px rgba(0, 0, 0, 0.1);
        }}
        
        .empty-state h2 {{
            font-size: 32px;
            color: #4b5563;
            margin-bottom: 16px;
        }}
        
        .empty-state p {{
            font-size: 18px;
            color: #9ca3af;
            margin-bottom: 32px;
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🎯 InterViwe-AR Dashboard</h1>
            <p>AI-Powered Interview Analysis & Performance Tracking</p>
        </div>
        
        <div class="stats-grid">
            <div class="stat-card">
                <div class="stat-value">{total_sessions}</div>
                <div class="stat-label">Total Sessions</div>
            </div>
            <div class="stat-card">
                <div class="stat-value">{total_words:,}</div>
                <div class="stat-label">Words Spoken</div>
            </div>
            <div class="stat-card">
                <div class="stat-value">{total_utterances}</div>
                <div class="stat-label">Utterances</div>
            </div>
            <div class="stat-card">
                <div class="stat-value">{int(avg_duration // 60)}:{int(avg_duration % 60):02d}</div>
                <div class="stat-label">Avg Duration</div>
            </div>
        </div>
        
        <h2 class="section-title">📚 Interview Sessions</h2>
        
        {"<div class='sessions-grid'>" + session_cards_html + "</div>" if session_cards_html else 
         "<div class='empty-state'><h2>No Sessions Yet</h2><p>Start your first interview on Quest 3 to see data here!</p></div>"}
        
        <div class="footer">
            <p>Generated by InterViwe-AR AI • Powered by Claude 3.7 Sonnet</p>
            <p>Real-time interview coaching with WebXR & Groq Whisper</p>
            <a href="/dashboard" class="refresh-btn">🔄 Refresh Dashboard</a>
        </div>
    </div>
</body>
</html>
"""
    
    return html


def parse_conversations(logs_dir: str) -> List[Dict]:
    """Parse all conversation JSON files and extract key metrics"""
    
    conversations = []
    json_files = glob.glob(os.path.join(logs_dir, "backup_*.json"))
    
    for filepath in sorted(json_files, key=os.path.getmtime, reverse=True):
        try:
            with open(filepath, 'r') as f:
                data = json.load(f)
            
            session_id = data.get('session_id', 'Unknown')
            start_time = data.get('start_time', '')
            transcript = data.get('transcript', [])
            
            # Calculate metrics
            total_words = sum(utt.get('word_count', 0) for utt in transcript)
            utterance_count = len(transcript)
            
            # Skip empty sessions (no words spoken)
            if total_words == 0:
                continue
            
            # Calculate duration
            if transcript:
                last_offset = transcript[-1].get('time_offset', 0)
                duration_seconds = int(last_offset)
                duration = f"{duration_seconds // 60}:{duration_seconds % 60:02d}"
            else:
                duration_seconds = 0
                duration = "0:00"
            
            # Parse datetime
            try:
                dt = datetime.fromisoformat(start_time)
                date = dt.strftime('%b %d, %Y')
                time = dt.strftime('%I:%M %p')
            except:
                date = "Unknown"
                time = "Unknown"
            
            conversations.append({
                'session_id': session_id,
                'date': date,
                'time': time,
                'total_words': total_words,
                'utterance_count': utterance_count,
                'duration': duration,
                'duration_seconds': duration_seconds,
                'filepath': filepath
            })
            
        except Exception as e:
            print(f"Error parsing {filepath}: {e}")
            continue
    
    return conversations
