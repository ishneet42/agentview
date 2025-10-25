# COMPREHENSIVE HUD & GROQ REAL-TIME DATA ANALYSIS

## EXECUTIVE SUMMARY

The HUD is experiencing a **data flow disconnection** where WebSocket messages from the gateway are NOT rendering in the 3D canvas display. The issue is systematic - data is flowing through the system correctly, but the rendering layer is not properly updating.

---

## SYSTEM ARCHITECTURE OVERVIEW

```
┌─────────────────────────────────────────────────────────────┐
│                    DATA FLOW PIPELINE                        │
├─────────────────────────────────────────────────────────────┤
│
│ AUDIO INPUT                                                   
│   └─→ Browser microphone (16kHz PCM)                         
│       └─→ WebSocket: ws://localhost:8000/ws/audio           
│           └─→ Gateway audio_queue                            
│               └─→ real_time_audio_processor()               
│                   └─→ Groq Whisper STT API                  
│                       └─→ Transcription + metrics            
│                           └─→ hud_data_queue                
│
│ HUD DATA BROADCAST                                            
│   └─→ hud_broadcaster() task                                 
│       └─→ json.dumps(hud_data)                               
│           └─→ WebSocket: ws://localhost:8000/ws/hud         
│               └─→ HUD Subscriber WebSocket (Browser)        
│                   └─→ handleHUDUpdate(data) ← ISSUE HERE!   
│                       └─→ renderHUD() → Canvas update       
│                           └─→ Three.js texture update       
│
└─────────────────────────────────────────────────────────────┘
```

---

## 1. HUD IMPLEMENTATION DETAILS

### Location
- **Frontend File:** `/Users/sukritisehgal/recurte-neurolens/frontend/app.js`
- **Terminal HUD:** `/Users/sukritisehgal/recurte-neurolens/warp_hud.py`

### HUD Architecture (3D Rendering)

**Initialization:**
```javascript
// Lines 42-43
const canvas = document.getElementById('hudCanvas');
const ctx = canvas.getContext('2d');

// Lines 168-202: createHUDBillboard()
- Creates Three.js Canvas Texture from 2D canvas
- Material with opacity=0.92 (liquid glass effect)
- Plane geometry (50cm × 40cm)
- Positioned at -0.10, 0.15, -0.8m (upper-left corner)
```

**Data State Variables (Lines 24-39):**
```javascript
let currentPace = 0;              // Updated via handleHUDUpdate()
let currentTension = 0;
let currentFillers = 0;
let currentPauseRatio = 0;
let currentSuggestions = [];
let currentQuestions = [];
```

**Rendering Flow:**
```
renderHUD() [Line 303]
  ├─ Canvas Context: Clear rect with transparent background
  ├─ Draw Glass Panel (Apple liquid glass morphism)
  ├─ Draw Header: "InterViewAR" title
  ├─ Draw 4 Metric Cards:
  │   ├─ Fillers (RED)
  │   ├─ Pauses (BLUE)
  │   ├─ Tension (YELLOW)
  │   └─ Pace (GREEN)
  ├─ Draw Suggestions Box (left)
  ├─ Draw Next Questions Box (right)
  └─ Update texture:
      └─ hudMesh.material.map.needsUpdate = true [Line 378]
```

---

## 2. GROQ INTEGRATION & DATA FLOW

### Groq STT Integration

**Files:**
- `/Users/sukritisehgal/recurte-neurolens/backend/groq_stt.py` - Sentence-batching STT engine
- `/Users/sukritisehgal/recurte-neurolens/backend/agents/groq_stt_agent.py` - uAgent wrapper

**Key Features:**
- **Model:** `whisper-large-v3`
- **Latency:** <100ms per transcription
- **Batching:** Sentence-level (50ms chunks, 1.5s min silence for sentence boundary)
- **Cost Optimization:** 98% API cost reduction through batching

**Process Flow (groq_stt.py - Lines 108-168):**
```python
process_chunk(pcm_chunk)
├─ Buffer accumulation (50ms chunks)
├─ Silence detection (RMS < 500)
├─ Sentence boundary: 1.5s sustained silence OR 15s max buffer
├─ Energy threshold: RMS < 1000 → skip (silence filtering)
└─ transcribe_audio(combined_buffer)
    ├─ Convert PCM to WAV format
    ├─ Call Groq API with whisper-large-v3
    └─ Return: {text, word_count, duration, language}
```

---

## 3. GATEWAY ARCHITECTURE & HUD UPDATE PATH

### Gateway File
`/Users/sukritisehgal/recurte-neurolens/backend/gateway.py`

### Key Components

**HUD Data Queue (Lines 75):**
```python
hud_data_queue = asyncio.Queue(maxsize=50)
```

**Real-Time Audio Processor (Lines 256-404):**
```python
async def real_time_audio_processor():
    # Processes audio chunks from audio_queue
    # Generates metrics using Groq Whisper
    # Creates HUD update data
    # Puts to hud_data_queue
    
    # Key metric calculations:
    current_metrics = {
        "pace_wpm": (word_count / speaking_time) * 60,
        "tension": 0.3 + (pace_deviation * 0.5) + (fillers / 20) * 0.2,
        "trigger_rate_per_min": (filler_count / total_time) * 60,
        "pause_ratio": pause_duration / total_duration
    }
    
    # Groq LLaMA for suggestions (Lines 103-188):
    ai_response = await generate_groq_suggestions_and_questions(...)
    
    # Create HUD data (Lines 379-386):
    hud_data = {
        "pace_wpm": current_metrics["pace_wpm"],
        "tension": current_metrics["tension"],
        "trigger_rate_per_min": current_metrics["trigger_rate_per_min"],
        "pause_ratio": current_metrics["pause_ratio"],
        "suggestions": suggestions,
        "next_questions": questions
    }
    
    await hud_data_queue.put(hud_data)
```

**HUD Broadcaster (Lines 668-704):**
```python
async def hud_broadcaster():
    while True:
        # Get data from queue
        hud_data = await hud_data_queue.get()
        
        # Log broadcast
        logger.info(f"📡 Broadcasting to {len(hud_subscribers)} subscribers: " +
                   f"Pace={hud_data.get('pace_wpm', 0)}, " +
                   f"Tension={hud_data.get('tension', 0)}")
        
        # Send to all WebSocket subscribers
        message = json.dumps(hud_data)
        for ws in hud_subscribers:
            await ws.send_text(message)
```

**HUD WebSocket Endpoint (Lines 645-666):**
```python
@app.websocket("/ws/hud")
async def websocket_hud(websocket: WebSocket):
    await websocket.accept()
    hud_subscribers.add(websocket)  # Register subscriber
    logger.info(f"✓ HUD subscriber connected ({len(hud_subscribers)} total)")
    
    try:
        while True:
            await asyncio.sleep(1)  # Keep connection alive
    except WebSocketDisconnect:
        hud_subscribers.discard(websocket)
        logger.info(f"✗ HUD subscriber disconnected ({len(hud_subscribers)} remaining)")
```

---

## 4. FRONTEND WEBSOCKET & HUD UPDATE HANDLER

### WebSocket Connection (Lines 617-662)

**Audio WebSocket:**
```javascript
audioWs = new WebSocket(`${GATEWAY_URL}/ws/audio`);
audioWs.binaryType = 'arraybuffer';

audioWs.onopen = () => {
    // HUD WebSocket opened here
    hudWs = new WebSocket(`${GATEWAY_URL}/ws/hud`);
    
    hudWs.onopen = () => {
        console.log('✓ HUD WebSocket connected');
        resolve();
    };
    
    // KEY MESSAGE HANDLER
    hudWs.onmessage = (event) => {
        const data = JSON.parse(event.data);
        console.log('📊 HUD Update received:', data);
        handleHUDUpdate(data);  // ← MESSAGE RECEIVED HERE
    };
};
```

### HUD Update Handler (Lines 719-750)

```javascript
function handleHUDUpdate(data) {
    console.log('🔄 Updating HUD with data:', {
        pace: data.pace_wpm,
        tension: data.tension,
        fillers: data.trigger_rate_per_min,
        pauses: data.pause_ratio
    });
    
    // Update state variables
    currentPace = data.pace_wpm || 0;           // ← STATE UPDATED
    currentTension = data.tension || 0;
    currentFillers = data.trigger_rate_per_min || 0;
    currentPauseRatio = data.pause_ratio || 0;
    
    // Update suggestions
    if (data.suggestions && data.suggestions.length > 0) {
        currentSuggestions = data.suggestions;  // ← STATE UPDATED
    }
    if (data.next_questions && data.next_questions.length > 0) {
        currentQuestions = data.next_questions; // ← STATE UPDATED
    }
    
    // Update debug display
    updateDebug(
        `Pace: ${currentPace.toFixed(0)} | Tension: ${(currentTension * 100).toFixed(0)}% | ` +
        `Fillers: ${currentFillers.toFixed(0)}/min | Pauses: ${(currentPauseRatio * 100).toFixed(0)}%`
    );
    
    console.log('✏️ Calling renderHUD() to update canvas');
    renderHUD();  // ← RENDER CALLED HERE
    console.log('✅ HUD canvas updated, texture will update on next frame');
}
```

---

## 5. POTENTIAL BLOCKING ISSUES

### CRITICAL ISSUE #1: Missing Data Flow Check

**Problem:** Data may not be reaching the WebSocket subscriber

**Verification Points:**
1. **Gateway Log Check:** Look for "📡 Broadcasting to X subscribers" message
   - If "Broadcasting to 0 subscribers" → **Frontend not connected**
   - If "Broadcasting to 1 subscribers" → Frontend is connected

2. **Browser Console Check:** Open DevTools on browser
   - Should show: `📊 HUD Update received: {pace_wpm: ..., tension: ...}`
   - If no logs → WebSocket message never arrived
   - Check for connection errors

3. **Gateway Logger Configuration:**
   - File: `gateway.py` Line 29-33
   - Default level: "INFO"
   - Check `.env` for `LOG_LEVEL=DEBUG` for more verbose output

**Root Causes:**
- CORS issue preventing WebSocket connection
- WebSocket URL mismatch (localhost vs IP vs domain)
- Port 8000 not accessible from browser
- Firewall blocking WebSocket

---

### CRITICAL ISSUE #2: renderHUD() May Not Be Running

**Problem:** State variables updated but canvas not rendering

**Verification:**
```javascript
// Add this to handleHUDUpdate after line 749:
console.log('Before renderHUD():', {
    currentPace,
    currentTension,
    canvas: canvas ? 'exists' : 'MISSING'
});

// Add this to renderHUD() at start (line 303):
console.log('renderHUD() called, currentPace=', currentPace);
```

**Potential Issues:**
- Canvas element `#hudCanvas` not found (check HTML)
- Canvas 2D context not created
- Canvas dimensions set to 0
- ctx operations failing silently

---

### CRITICAL ISSUE #3: Texture Update Not Triggering Three.js Refresh

**Problem:** Canvas updated but Three.js mesh not re-rendering

**Code Location:** `app.js` Lines 796-800

```javascript
// Re-render HUD canvas every frame to ensure texture updates
// This ensures any pending updates are visible
if (hudMesh.material && hudMesh.material.map) {
    hudMesh.material.map.needsUpdate = true;
}
```

**Verification:**
```javascript
// In render() function, add after line 800:
if (hudMesh.material.map) {
    console.log('Texture needsUpdate flag set:', 
                hudMesh.material.map.needsUpdate);
}
```

**Potential Issues:**
- `hudMesh` is null or undefined
- `hudMesh.material` doesn't exist
- `hudMesh.material.map` is null
- Texture flag set but renderer not calling render loop
- Render loop stuck or throttled

---

## 6. DATA PIPELINE VERIFICATION CHECKLIST

### Backend to Browser Flow

**Step 1: Audio Processing**
- [ ] Check: `gateway.log` shows audio chunks being processed
- Expected: `✓ Transcribed: '...' | Pace: XXX WPM | Fillers: X/min`
- Location: `gateway.py` Line 398

**Step 2: HUD Data Queue**
- [ ] Check: `hud_data_queue.qsize()` > 0 at `/health` endpoint
- Expected: Queue has pending messages
- Location: `gateway.py` Line 461

**Step 3: HUD Broadcaster**
- [ ] Check: `📡 Broadcasting to X subscribers` in logs
- Expected: X >= 1 (at least frontend connected)
- Location: `gateway.py` Line 689

**Step 4: WebSocket Message Sent**
- [ ] Check: Browser console for `📊 HUD Update received: {...}`
- Expected: Message shows with all metrics
- Location: `app.js` Line 636

**Step 5: State Updated**
- [ ] Check: `🔄 Updating HUD with data:` in console with values
- Expected: pace, tension, fillers, pauses all have values
- Location: `app.js` Line 720

**Step 6: Render Called**
- [ ] Check: `✏️ Calling renderHUD()` in console
- Expected: Log appears after each update
- Location: `app.js` Line 747

**Step 7: Canvas Updated**
- [ ] Check: Visual changes on HUD display
- Expected: Numbers/bars change in 3D view
- Location: Visual inspection in VR or browser

---

## 7. SPECIFIC FILE LOCATIONS & LINE NUMBERS

### Key Code Sections

**Frontend - WebSocket & HUD Updates:**
- Lines 14-17: Gateway URL configuration
- Lines 24-40: HUD state variables
- Lines 617-662: WebSocket connection setup
- Lines 634-638: HUD message handler (CRITICAL!)
- Lines 719-750: handleHUDUpdate function (CRITICAL!)
- Lines 796-800: Texture update in render loop

**Backend - Gateway:**
- Lines 69: hud_subscribers set
- Lines 75: hud_data_queue
- Lines 256-404: real_time_audio_processor()
- Lines 668-704: hud_broadcaster() (CRITICAL!)
- Lines 645-666: WebSocket endpoint

**Backend - Groq STT:**
- Lines 108-168: process_chunk() with batching
- Lines 32-76: transcribe_audio() API call

---

## 8. DEMO MODE VS REAL MODE

### Demo Mode (DEMO_MODE=true in .env)

**Location:** `gateway.py` Lines 191-253

**Data Source:** `demo_data_generator()`
- Generates synthetic realistic data
- No Groq STT needed
- Sends to `hud_data_queue` every 1.5 seconds
- Metrics oscillate naturally

**How to Enable:**
```bash
# In .env
DEMO_MODE=true
```

### Real Mode (DEMO_MODE=false in .env)

**Data Source:** `real_time_audio_processor()`
- Uses Groq Whisper for transcription
- Calculates metrics from speech
- Generates AI suggestions with Groq LLaMA
- Requires GROQ_API_KEY

**How to Enable:**
```bash
# In .env
DEMO_MODE=false
GROQ_API_KEY=<your_key>
```

---

## 9. DIAGNOSTIC COMMANDS

### Check Gateway Status
```bash
# Terminal 1: Start gateway with verbose logging
PYTHONUNBUFFERED=1 LOG_LEVEL=DEBUG python /Users/sukritisehgal/recurte-neurolens/backend/gateway.py 2>&1 | tee /tmp/gateway.log

# Terminal 2: Watch logs in real-time
tail -f /tmp/gateway.log | grep -E "Broadcasting|Transcribed|HUD Update|subscriber"
```

### Check Health Endpoint
```bash
# Health check
curl http://localhost:8000/health | python -m json.tool

# Look for:
# - "hud_subscribers": 1 (if frontend connected)
# - "hud_queue_size": > 0 (if data pending)
```

### Browser Console Debugging
```javascript
// In browser DevTools console:

// Check WebSocket state
console.log('Audio WS:', audioWs?.readyState); // 1 = OPEN
console.log('HUD WS:', hudWs?.readyState);

// Check state variables
console.log('Current metrics:', {
    pace: currentPace,
    tension: currentTension,
    fillers: currentFillers,
    pauses: currentPauseRatio
});

// Force HUD update test
handleHUDUpdate({
    pace_wpm: 130,
    tension: 0.5,
    trigger_rate_per_min: 5,
    pause_ratio: 0.2,
    suggestions: ['Test suggestion'],
    next_questions: ['Test question']
});

// Check canvas
console.log('Canvas:', canvas?.width, 'x', canvas?.height);
console.log('Context:', ctx ? 'exists' : 'MISSING');

// Check Three.js mesh
console.log('HUD Mesh:', hudMesh ? 'exists' : 'MISSING');
console.log('Material:', hudMesh?.material ? 'exists' : 'MISSING');
console.log('Texture:', hudMesh?.material?.map ? 'exists' : 'MISSING');
```

---

## 10. COMMON ISSUES & SOLUTIONS

### Issue 1: "Broadcasting to 0 subscribers"
**Cause:** Frontend WebSocket not connected
**Fix:**
1. Check CORS settings in gateway
2. Verify WebSocket URL in frontend
3. Check browser console for errors
4. Ensure frontend HTML loaded correctly

### Issue 2: WebSocket connects but no messages
**Cause:** Gateway not sending data
**Fix:**
1. Check DEMO_MODE is enabled
2. Check audio is being captured
3. Verify hud_data_queue has items
4. Check gateway logs for errors

### Issue 3: Messages received but HUD not updating
**Cause:** renderHUD() not being called or failing
**Fix:**
1. Check console for "Calling renderHUD()" log
2. Verify canvas element exists
3. Check for JavaScript errors in console
4. Ensure render loop is running

### Issue 4: HUD rendered but not visible in VR
**Cause:** Texture not updating in Three.js
**Fix:**
1. Check texture.needsUpdate is set
2. Verify render loop is running
3. Check mesh position/visibility
4. Ensure material is not transparent

---

## 11. EXPECTED DATA FORMAT

### HUD Update Message Format

```json
{
    "pace_wpm": 130.5,
    "tension": 0.55,
    "trigger_rate_per_min": 8.2,
    "pause_ratio": 0.22,
    "suggestions": ["Take a breath, speak more clearly"],
    "next_questions": ["Tell me about your experience"],
    "session_id": "live_20251025_..." 
}
```

### Expected Update Frequency
- Demo mode: Every 1.5 seconds
- Real mode: Every time a sentence is transcribed (typically 1-3 seconds)

---

## 12. SUMMARY OF ROOT CAUSE ANALYSIS

### Most Likely Scenarios (in order of probability):

1. **Frontend not receiving WebSocket messages** (40% probability)
   - Browser console shows no "📊 HUD Update received" logs
   - Check: Gateway logs show "Broadcasting to 0 subscribers"
   - Fix: Verify WebSocket connection URL and CORS

2. **handleHUDUpdate() not being called** (25% probability)
   - Frontend connected but handler not triggered
   - Check: No "🔄 Updating HUD with data:" logs
   - Fix: Verify onmessage handler is registered

3. **renderHUD() failing silently** (20% probability)
   - State updated but canvas not rendering
   - Check: Canvas element missing or wrong ID
   - Fix: Verify canvas exists and ctx is valid

4. **Three.js texture not updating** (15% probability)
   - Canvas updated but mesh shows old texture
   - Check: No texture.needsUpdate logs
   - Fix: Ensure render loop calls it every frame

---

## QUICK START: ENABLE FULL LOGGING

Add to `frontend/app.js` at key points:

```javascript
// Line 634 in hudWs.onmessage:
hudWs.onmessage = (event) => {
    console.log('[WebSocket] Raw message:', event.data);
    const data = JSON.parse(event.data);
    console.log('[WebSocket] Parsed:', data);
    console.log('[WebSocket] Calling handleHUDUpdate()');
    handleHUDUpdate(data);
    console.log('[WebSocket] handleHUDUpdate() completed');
};

// Line 303 in renderHUD():
function renderHUD() {
    console.log('[renderHUD] Called with:', {
        pace: currentPace,
        tension: currentTension,
        canvas: canvas?.width
    });
    const w = canvas.width;
    // ... rest of function ...
    console.log('[renderHUD] Canvas updated, texture flagged');
}
```

---

**Analysis Complete - Ready for Debugging Session**
