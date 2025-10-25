# 💬 Conversation Logging - Complete Guide

**Status:** ✅ **Fully Implemented and Active!**  
**Updated:** October 25, 2024, 7:10 AM

---

## 🎯 **What It Does**

Automatically saves all transcribed conversations with:
- ✅ **Full transcript** with timestamps
- ✅ **Metrics snapshots** (pace, fillers, tension, pauses)
- ✅ **AI suggestions** and next questions
- ✅ **Session metadata** (start time, duration, word count)
- ✅ **Structured JSON format** for analysis

---

## 📁 **Where Conversations Are Saved**

### **Location:**
```
backend/logs/conversations/
```

### **File Format:**
```
session_<session_id>_<timestamp>.json
```

### **Example:**
```
backend/logs/conversations/session_live_20251025_071015_20251025_071530.json
```

---

## 📊 **What Gets Logged**

### **1. Session Metadata**
```json
{
  "session_id": "live_20251025_071015",
  "start_time": "2024-10-25T07:10:15.395123",
  "end_time": "2024-10-25T07:15:30.123456"
}
```

### **2. Full Transcript**
```json
{
  "transcript": [
    {
      "timestamp": 1729864215.5,
      "time_offset": 0.0,
      "text": "Hello, I'm here for the interview",
      "word_count": 6,
      "metrics": {}
    },
    {
      "timestamp": 1729864218.3,
      "time_offset": 2.8,
      "text": "I have 5 years of experience in software development",
      "word_count": 9,
      "metrics": {}
    }
  ]
}
```

### **3. Metrics History**
```json
{
  "metrics_history": [
    {
      "timestamp": "2024-10-25T07:10:25.500000",
      "metrics": {
        "pace_wpm": 145.3,
        "tension": 0.45,
        "trigger_rate_per_min": 2.1,
        "pause_ratio": 0.18
      }
    }
  ]
}
```

### **4. AI Suggestions**
```json
{
  "ai_suggestions": [
    {
      "timestamp": 1729864220.1,
      "suggestion": "Maintain steady pace - good communication",
      "next_question": "Can you elaborate on your experience?"
    }
  ]
}
```

---

## 🔄 **Automatic Features**

### **1. Auto-Start on Boot**
- ✅ Session starts when gateway launches
- ✅ Session ID: `live_YYYYMMDD_HHMMSS`
- ✅ Logged: "Started logging session: live_20251025_071015"

### **2. Auto-Save on Shutdown**
- ✅ Saves conversation when server stops
- ✅ Logged: "💾 Saving conversation before shutdown..."

### **3. Periodic Backups**
- ✅ Every **2 minutes** during active session
- ✅ Saved as: `backup_<session_id>_<timestamp>.json`
- ✅ Prevents data loss if server crashes

### **4. Metrics Snapshots**
- ✅ Every **10 seconds**
- ✅ Tracks metric changes over time
- ✅ Useful for analysis and visualization

---

## 🌐 **API Endpoints**

### **1. Get Current Transcript**
```bash
GET https://10.0.6.17:8000/conversation/transcript
```

**Response:**
```json
{
  "transcript": "[0:00] Hello, I'm here for the interview\n[0:03] I have 5 years...",
  "summary": {
    "session_id": "live_20251025_071015",
    "start_time": "2024-10-25T07:10:15.395123",
    "utterance_count": 15,
    "total_words": 234,
    "duration": "5:15",
    "ai_suggestions_count": 8
  }
}
```

### **2. Manually Save Conversation**
```bash
POST https://10.0.6.17:8000/conversation/save
```

**Response:**
```json
{
  "status": "saved",
  "filepath": "logs/conversations/session_live_20251025_071015_20251025_071530.json",
  "message": "Conversation saved and new session started"
}
```

**Note:** Automatically starts a new session after saving!

### **3. Check Logging Status**
```bash
GET https://10.0.6.17:8000/health
```

**Response includes:**
```json
{
  "conversation_logging": {
    "active_session": true,
    "session_summary": {
      "session_id": "live_20251025_071015",
      "utterance_count": 15,
      "total_words": 234,
      "duration": "5:15"
    }
  }
}
```

---

## 📝 **Example Saved File**

```json
{
  "session_id": "live_20251025_071015",
  "start_time": "2024-10-25T07:10:15.395123",
  "end_time": "2024-10-25T07:15:30.123456",
  "transcript": [
    {
      "timestamp": 1729864215.5,
      "time_offset": 0.0,
      "text": "Hello, I'm here for the interview",
      "word_count": 6,
      "metrics": {}
    },
    {
      "timestamp": 1729864218.3,
      "time_offset": 2.8,
      "text": "I have 5 years of experience",
      "word_count": 6,
      "metrics": {}
    }
  ],
  "metrics_history": [
    {
      "timestamp": "2024-10-25T07:10:25.500000",
      "metrics": {
        "pace_wpm": 145.3,
        "tension": 0.45,
        "trigger_rate_per_min": 2.1,
        "pause_ratio": 0.18
      }
    }
  ],
  "ai_suggestions": [
    {
      "timestamp": 1729864220.1,
      "suggestion": "Maintain steady pace",
      "next_question": "Can you elaborate?"
    }
  ],
  "final_metrics": {
    "pace_wpm": 142.5,
    "tension": 0.42,
    "trigger_rate_per_min": 2.3,
    "pause_ratio": 0.16
  },
  "session_start_timestamp": 1729864215.5
}
```

---

## 🔧 **Configuration**

### **Environment Variable:**
```bash
CONVERSATION_LOGS_DIR=./logs/conversations
```

**Default:** `./logs/conversations`

### **Change Log Directory:**
```bash
# In .env file
CONVERSATION_LOGS_DIR=/custom/path/to/logs
```

---

## 📊 **Log File Analysis**

### **Read with Python:**
```python
import json

with open('logs/conversations/session_live_20251025_071015_20251025_071530.json') as f:
    session = json.load(f)

print(f"Session: {session['session_id']}")
print(f"Duration: {session['duration']}")
print(f"Utterances: {len(session['transcript'])}")

# Print transcript
for utterance in session['transcript']:
    print(f"[{utterance['time_offset']:.1f}s] {utterance['text']}")
```

### **Search Conversations:**
```python
import json
import os
from pathlib import Path

logs_dir = Path('logs/conversations')

# Find sessions with keyword
keyword = "experience"
for filepath in logs_dir.glob('session_*.json'):
    with open(filepath) as f:
        session = json.load(f)
    
    for utterance in session['transcript']:
        if keyword.lower() in utterance['text'].lower():
            print(f"Found in {filepath.name}: {utterance['text']}")
```

---

## 🎯 **Use Cases**

### **1. Interview Analysis**
- Review candidate responses
- Analyze communication patterns
- Track filler word usage
- Measure response pace

### **2. Coaching Review**
- Review AI suggestions given
- Track metric improvements
- Identify problem areas
- Measure progress over time

### **3. Training Data**
- Collect conversation examples
- Train ML models
- Improve AI suggestions
- Build conversation corpus

### **4. Compliance & Records**
- Legal documentation
- Performance reviews
- Quality assurance
- Audit trail

---

## 🔄 **Backup Strategy**

### **Automatic Backups:**
- Every 2 minutes during active session
- Saved as: `backup_<session_id>_<timestamp>.json`
- Prevents data loss

### **Manual Backup:**
```bash
curl -X POST https://10.0.6.17:8000/conversation/save
```

### **Restore from Backup:**
Backups are full session snapshots - just use them as regular session files!

---

## 📈 **Storage Requirements**

### **Typical Session:**
- **Duration:** 30 minutes
- **Utterances:** ~100
- **File size:** ~50-100 KB

### **Daily Usage (10 sessions):**
- **Files:** 10 JSON files
- **Storage:** ~500 KB - 1 MB

### **Monthly:**
- **Files:** ~300 files
- **Storage:** ~15-30 MB

**Recommendation:** Archive old sessions monthly to keep directory clean.

---

## 🗑️ **Cleanup Old Logs**

### **Manual Cleanup:**
```bash
# Delete logs older than 30 days
find backend/logs/conversations -name "*.json" -mtime +30 -delete
```

### **Archive Old Logs:**
```bash
# Archive logs to .tar.gz
cd backend/logs/conversations
tar -czf archive_$(date +%Y%m).tar.gz session_*.json
rm session_*.json
```

---

## ✅ **Current Status**

### **Active:**
- ✅ Conversation logger initialized
- ✅ Session started: `live_20251025_071015`
- ✅ Saving to: `logs/conversations/`
- ✅ Auto-backup every 2 minutes
- ✅ Metrics snapshots every 10 seconds
- ✅ AI suggestions logged
- ✅ Auto-save on shutdown

### **Log Messages:**
```
2025-10-25 07:10:15 - conversation_logger - INFO - ✓ Conversation logger initialized - saving to logs/conversations
2025-10-25 07:10:15 - conversation_logger - INFO - ✓ Started logging session: live_20251025_071015
```

---

## 🚀 **Quick Start**

### **1. Check Current Session:**
```bash
curl https://10.0.6.17:8000/health | jq .conversation_logging
```

### **2. Get Transcript:**
```bash
curl https://10.0.6.17:8000/conversation/transcript
```

### **3. Save Conversation:**
```bash
curl -X POST https://10.0.6.17:8000/conversation/save
```

### **4. View Saved Files:**
```bash
ls -lh backend/logs/conversations/
```

### **5. Read a File:**
```bash
cat backend/logs/conversations/session_*.json | jq .
```

---

## 🎊 **Summary**

**Your conversations are now being saved!**

✅ **Automatic logging** starts with gateway  
✅ **Full transcripts** with timestamps  
✅ **Metrics tracking** over time  
✅ **AI suggestions** recorded  
✅ **Periodic backups** every 2 minutes  
✅ **Auto-save** on shutdown  
✅ **API endpoints** for access  
✅ **Structured JSON** format  
✅ **Easy analysis** with Python  

**Every word spoken is now permanently recorded!** 💾✨

---

**Last Updated:** October 25, 2024, 7:11 AM
