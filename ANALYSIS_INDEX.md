# HUD Real-Time Data Investigation - Complete Analysis

**Date:** October 25, 2024  
**Investigation Status:** COMPLETE  
**Problem:** Real-time HUD data not appearing on display

## Quick Start

**3 Documents Have Been Created:**

### 1. INVESTIGATION_SUMMARY.txt (Read This First!)
- **Length:** 2-page text summary
- **Purpose:** Quick reference guide
- **Contents:**
  - Investigation scope overview
  - Critical code locations (with line numbers)
  - Most likely root causes (ranked by probability)
  - 5-step diagnostic checklist (5-10 minutes)
  - Common issues and quick fixes
  - What's working vs. what's broken

**Start Here** if you have 5-10 minutes.

---

### 2. DEBUG_CHECKLIST.md (Tactical Guide)
- **Length:** 6-page practical guide
- **Purpose:** Step-by-step troubleshooting
- **Contents:**
  - 5-step diagnostic flow (exactly what to check)
  - Quick fix checklists for 4 common issues
  - Detailed logging setup instructions
  - Data flow verification at each stage
  - Performance checks
  - Emergency restart procedures
  - Success indicators

**Use This** when actually debugging the system.

---

### 3. HUD_DATA_FLOW_ANALYSIS.md (Deep Dive)
- **Length:** 12-page technical analysis
- **Purpose:** Comprehensive understanding
- **Contents:**
  - Complete system architecture diagram
  - HUD implementation details (with code)
  - Groq integration and data flow
  - Gateway architecture and HUD update path
  - Frontend WebSocket and HUD handler code
  - 4 critical blocking issues (detailed)
  - Data pipeline verification checklist
  - Specific file locations and line numbers
  - Demo vs. real mode comparison
  - Diagnostic commands with expected output
  - Common issues and solutions
  - Root cause analysis with 4 scenarios
  - Quick start logging suggestions

**Read This** for complete technical understanding.

---

## The 3 Most Important Facts

### 1. The Data Flow Path
```
Microphone (16kHz PCM)
    ↓ [Binary WebSocket /ws/audio]
Gateway audio_processor
    ↓ [Groq Whisper transcription]
Metric calculations
    ↓ [hud_data_queue]
HUD Broadcaster task
    ↓ [JSON WebSocket /ws/hud]
Browser hudWs.onmessage handler
    ↓ [handleHUDUpdate() called]
State variables updated
    ↓ [renderHUD() called]
Canvas 2D drawing
    ↓ [texture.needsUpdate = true]
Three.js mesh texture refresh
    ↓ [Visual display updates]
HUD shows real-time metrics
```

### 2. The Most Likely Issue
**Frontend WebSocket not receiving messages** (40% probability)
- Check: Gateway logs show "Broadcasting to 0 subscribers"
- Fix: Verify WebSocket connection, restart frontend

### 3. The Quickest Diagnostic
```bash
# Step 1: Backend sending?
curl http://localhost:8000/health | grep hud_queue_size

# Step 2: Frontend connected?
curl http://localhost:8000/health | grep hud_subscribers

# Step 3: Messages arriving?
# Open browser console (F12), look for "HUD Update received" logs
```

---

## Critical Code Sections (Reference)

### Backend (Python)

**File:** `/backend/gateway.py`

| Line(s) | Component | Check For |
|---------|-----------|-----------|
| 69 | hud_subscribers set | Stores all connected WebSocket clients |
| 75 | hud_data_queue | Where HUD data is staged |
| 256-404 | real_time_audio_processor() | Generates metrics from audio |
| 379-386 | HUD data creation | Formats update message |
| 668-704 | hud_broadcaster() | Sends to all subscribers |
| 689 | Broadcasting log | "📡 Broadcasting to X subscribers" |

### Frontend (JavaScript)

**File:** `/frontend/app.js`

| Line(s) | Component | Check For |
|---------|-----------|-----------|
| 14-17 | GATEWAY_URL | Correct ws://localhost:8000 |
| 24-40 | HUD state variables | currentPace, currentTension, etc. |
| 617-662 | connectWebSockets() | WebSocket setup |
| 634-638 | hudWs.onmessage | Receives messages ← CRITICAL |
| 719-750 | handleHUDUpdate() | Updates state + calls renderHUD ← CRITICAL |
| 303-379 | renderHUD() | Draws on canvas ← CRITICAL |
| 796-800 | texture.needsUpdate | Flags Three.js to refresh |

---

## The Diagnostic Flow

### Option A: Quick (5 minutes)
1. Read INVESTIGATION_SUMMARY.txt
2. Run 5-step diagnostic checklist
3. Check gateway logs and browser console
4. Done!

### Option B: Thorough (30 minutes)
1. Read HUD_DATA_FLOW_ANALYSIS.md
2. Set up detailed logging per DEBUG_CHECKLIST.md
3. Trace data through entire pipeline
4. Identify exact break point
5. Fix and verify

### Option C: Expert (Continuous)
1. Keep DEBUG_CHECKLIST.md open
2. Run sanity checks every 5 minutes
3. Monitor both backend logs and browser console
4. Adjust and test iteratively

---

## Key Verification Points

### Backend is Sending? 
```bash
grep "Broadcasting" /tmp/gateway.log
# Should show: "📡 Broadcasting to N subscribers"
# If N=0: Frontend not connected
# If N≥1: Frontend connected
```

### Frontend Receiving?
```javascript
// In browser console (F12):
console.log('HUD WS state:', hudWs.readyState); // Should be 1 (OPEN)
// When you speak, should see:
// "📊 HUD Update received: {...}"
```

### State Updated?
```javascript
// In browser console:
console.log({pace: currentPace, tension: currentTension});
// Should show non-zero values
```

### Canvas Rendered?
```javascript
// In browser console:
console.log('Canvas:', canvas?.width, canvas?.height); // Should be 1024x1024
console.log('Mesh exists:', hudMesh ? 'yes' : 'NO');
```

### Visual Change?
- Look at HUD display in VR or browser
- Numbers should update every 1-2 seconds
- Bars should move up/down as you speak

---

## The 4 Root Cause Scenarios

### Scenario 1: Frontend Not Receiving (40% probability)
- Symptom: Gateway logs show "Broadcasting to 0 subscribers"
- Root cause: WebSocket connection failed
- Fix: Restart frontend, check URL, verify CORS

### Scenario 2: Handler Not Called (25% probability)
- Symptom: WebSocket connected but no "HUD Update received" in console
- Root cause: onmessage handler not registered or failing
- Fix: Check for JavaScript errors, verify handler code

### Scenario 3: Rendering Fails (20% probability)
- Symptom: "HUD Update received" logs but no renderHUD() logs
- Root cause: Canvas missing or renderHUD() failing silently
- Fix: Verify canvas element, check for errors, test manually

### Scenario 4: Texture Not Updating (15% probability)
- Symptom: Canvas updates but visual not changing in VR
- Root cause: Three.js not refreshing texture or render loop stopped
- Fix: Check texture.needsUpdate, verify render loop, check mesh visibility

---

## Files in This Analysis

```
/Users/sukritisehgal/recurte-neurolens/
├── INVESTIGATION_SUMMARY.txt          ← START HERE (2 pages)
├── DEBUG_CHECKLIST.md                 ← USE THIS WHILE DEBUGGING (6 pages)
├── HUD_DATA_FLOW_ANALYSIS.md          ← DEEP DIVE (12 pages)
├── ANALYSIS_INDEX.md                  ← THIS FILE
│
├── frontend/app.js                    (820 lines) - HUD + WebSocket
├── backend/gateway.py                 (820 lines) - Data broadcast
├── backend/groq_stt.py                (223 lines) - Transcription
│
├── DETAILED_HUD_GUIDE.md              - 6 metrics explanation
├── GROQ_DATA_ANALYSIS.md              - Groq integration details
├── AUTO_REFRESH_FEATURE.md            - Disconnect recovery
└── CURRENT_STATUS.md                  - Demo mode info
```

---

## How to Use These Documents

### I have 5 minutes
Read: **INVESTIGATION_SUMMARY.txt**
- Quick overview of the problem
- List of critical code locations
- 5-step diagnostic checklist
- Common quick fixes

### I have 15 minutes
Read: **DEBUG_CHECKLIST.md** (sections 1-5)
- Step-by-step what to check
- Where to look for each issue
- Quick fix procedures

### I have 1 hour
Read: **HUD_DATA_FLOW_ANALYSIS.md**
- Complete system architecture
- Line-by-line code analysis
- Detailed troubleshooting
- Diagnostic commands with expected output

### I'm actively debugging
Keep open: **DEBUG_CHECKLIST.md**
- Follow the 5-step diagnostic flow
- Check each fix in order
- Verify success at each step

---

## Success Criteria

You'll know the issue is fixed when you see:

**Backend:**
```
✓ HUD subscriber connected (1 total)
🎤 Transcribing '...' | Pace: 130 WPM | Fillers: 5/min
📡 Broadcasting to 1 subscribers: Pace=130, Tension=0.55
```

**Browser Console:**
```
✓ HUD WebSocket connected
📊 HUD Update received: {pace_wpm: 130, tension: 0.55, ...}
🔄 Updating HUD with data: {pace: 130, tension: 0.55, ...}
✏️ Calling renderHUD()
✅ HUD canvas updated
```

**Visual:**
- Numbers update on HUD every 1-2 seconds
- Bars move as you speak
- Coaching cues change

---

## Emergency Procedures

### If Everything is Broken
```bash
# Stop all processes
pkill -f gateway.py
pkill -f warp_hud

# Start fresh
cd /Users/sukritisehgal/recurte-neurolens
python backend/gateway.py &
# Then refresh frontend page
```

### If WebSocket Won't Connect
```bash
# Check backend running
curl http://localhost:8000/

# Check port available
lsof -i :8000

# Check for errors
tail -50 /tmp/gateway.log | grep -i error
```

### If Logs Are Confusing
```bash
# Clear and restart with fresh logs
rm -f /tmp/gateway.log
PYTHONUNBUFFERED=1 LOG_LEVEL=DEBUG python backend/gateway.py 2>&1 | tee /tmp/gateway.log
```

---

## Next Actions

1. **Right Now:** Read INVESTIGATION_SUMMARY.txt (5 min)
2. **First Step:** Run the 5-step diagnostic checklist (10 min)
3. **If Still Broken:** Follow DEBUG_CHECKLIST.md issue-specific fixes
4. **If Very Stuck:** Read HUD_DATA_FLOW_ANALYSIS.md for deep understanding

---

## Document Stats

| Document | Pages | Type | Read Time |
|----------|-------|------|-----------|
| INVESTIGATION_SUMMARY.txt | 2 | Quick Reference | 5 min |
| DEBUG_CHECKLIST.md | 6 | Tactical Guide | 15 min |
| HUD_DATA_FLOW_ANALYSIS.md | 12 | Technical Deep Dive | 45 min |
| ANALYSIS_INDEX.md | 2 | Navigation Guide | 5 min |
| **Total** | **22** | **Complete Analysis** | **70 min** |

---

**Ready to debug? Start with INVESTIGATION_SUMMARY.txt!**

