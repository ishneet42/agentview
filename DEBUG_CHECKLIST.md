# HUD Real-Time Data - DEBUG CHECKLIST

## Quick Diagnostic Path (5-10 minutes)

### Step 1: Check Backend Communication (2 min)

**Terminal:**
```bash
curl http://localhost:8000/health | python -m json.tool
```

**Look for:**
```json
{
  "metrics": {
    "hud_subscribers": 1,     ← Should be 1 or more (0 = frontend NOT connected)
    "hud_queue_size": 5       ← Should be > 0 (data in queue)
  }
}
```

**Result:**
- [ ] hud_subscribers >= 1? → WebSocket connected ✅
- [ ] hud_queue_size > 0? → Data flowing ✅
- [ ] Both yes? → Skip to Step 3
- [ ] hud_subscribers = 0? → Go to Step 2

---

### Step 2: Check Frontend WebSocket Connection (2 min)

**Browser Console (F12):**
```javascript
console.log('HUD WS State:', hudWs?.readyState);
// 0 = CONNECTING, 1 = OPEN, 2 = CLOSING, 3 = CLOSED
```

**Look for:**
```javascript
HUD WS State: 1  ← OPEN (connected) ✅
HUD WS State: 0  ← CONNECTING (still trying)
HUD WS State: 3  ← CLOSED (disconnected) ❌
```

**If CLOSED (3):**
1. Check browser console for WebSocket errors
2. Verify URL: `ws://localhost:8000/ws/hud` is correct
3. Check if backend is running: `ps aux | grep gateway.py`
4. Check firewall: `lsof -i :8000`

**If OPEN (1):** → Go to Step 3

---

### Step 3: Check Message Reception (1 min)

**Browser Console:**
```javascript
// Check for logs when you speak
// Should see these logs appearing:
"📊 HUD Update received: {pace_wpm: 130, tension: 0.55, ...}"
```

**Search for:**
1. Press Ctrl+K to clear console
2. Speak some words
3. Look for "HUD Update received" message

**Result:**
- [ ] Message appears? → Data reaching frontend ✅ Go to Step 4
- [ ] No message? → Backend not sending or WebSocket broken ❌ Go to Step 2

---

### Step 4: Check State Update (1 min)

**Browser Console:**
```javascript
console.log('Current metrics:', {
    pace: currentPace,
    tension: currentTension,
    fillers: currentFillers
});
// Should show values from last update
```

**Expected:**
```javascript
{
    pace: 125,           ← Should not be 0
    tension: 0.55,
    fillers: 8
}
```

**Result:**
- [ ] Values > 0? → State updated ✅ Go to Step 5
- [ ] All 0? → handleHUDUpdate() not running ❌

---

### Step 5: Check Rendering (1 min)

**Browser Console:**
```javascript
console.log('Canvas:', canvas?.width, canvas?.height);
console.log('HUD Mesh:', hudMesh ? 'exists' : 'MISSING');
console.log('Material:', hudMesh?.material?.map ? 'texture exists' : 'NO TEXTURE');
```

**Expected:**
```javascript
Canvas: 1024 1024        ← Should not be 0
HUD Mesh: exists         ← Should exist
Material: texture exists ← Should exist
```

**Result:**
- [ ] Canvas exists and sized? ✅
- [ ] Mesh and texture exist? ✅
- [ ] Visual change on HUD? ✅ ISSUE RESOLVED!
- [ ] Canvas or mesh missing? ❌ Check HTML

---

## Quick Fix Checklist

### Issue: "Broadcasting to 0 subscribers"

**Problem:** Frontend WebSocket not connecting

**Fixes to try (in order):**
1. [ ] Restart frontend (refresh page in Quest 3)
2. [ ] Check gateway logs: `tail -50 /tmp/gateway.log | grep -i websocket`
3. [ ] Verify gateway running: `curl http://localhost:8000/`
4. [ ] Check CORS: Look for "CORS" errors in browser console
5. [ ] Verify URL: `ws://localhost:8000/ws/hud`
6. [ ] Check firewall: `sudo lsof -i :8000`

---

### Issue: Connected but no messages

**Problem:** WebSocket connected but no data flowing

**Fixes to try (in order):**
1. [ ] Check DEMO_MODE in `.env`: `echo $DEMO_MODE`
   - If empty or "false", set `DEMO_MODE=true`
2. [ ] Restart gateway: `pkill -f gateway.py`
3. [ ] Check logs: `tail -f /tmp/gateway.log | grep -E "Broadcasting|Transcribed"`
4. [ ] Verify audio: Speak and check for transcription logs

---

### Issue: Messages received but HUD not updating

**Problem:** WebSocket data arriving but not rendering

**Fixes to try (in order):**
1. [ ] Check console logs: Look for "Calling renderHUD()"
   - If missing, something between receiving and rendering is broken
2. [ ] Verify canvas element exists:
   ```javascript
   document.getElementById('hudCanvas') ? 'exists' : 'MISSING'
   ```
3. [ ] Check for JavaScript errors in console (red messages)
4. [ ] Force update test:
   ```javascript
   handleHUDUpdate({
       pace_wpm: 130,
       tension: 0.5,
       trigger_rate_per_min: 5,
       pause_ratio: 0.2,
       suggestions: ['test'],
       next_questions: ['test?']
   });
   ```

---

### Issue: HUD rendered but not visible in VR

**Problem:** Canvas updating but Three.js not showing changes

**Fixes to try (in order):**
1. [ ] Check texture update:
   ```javascript
   if (hudMesh?.material?.map) {
       console.log('Texture needsUpdate:', hudMesh.material.map.needsUpdate);
   }
   ```
2. [ ] Verify render loop running:
   ```javascript
   // Should call renderer.render() every frame
   // Watch console for rapid logs
   setInterval(() => console.log('render frame'), 100);
   ```
3. [ ] Check mesh visibility:
   ```javascript
   console.log('Mesh visible:', hudMesh?.visible);
   console.log('Mesh position:', hudMesh?.position);
   ```
4. [ ] Verify material opacity:
   ```javascript
   console.log('Material opacity:', hudMesh?.material?.opacity);
   // Should be 0.92 (not 0)
   ```

---

## Detailed Logging Setup (For Deep Debugging)

### Enable Full Logging in Frontend

**Add to `frontend/app.js` at line 635 (in hudWs.onmessage):**
```javascript
hudWs.onmessage = (event) => {
    console.log('[WS] Raw:', event.data);
    try {
        const data = JSON.parse(event.data);
        console.log('[WS] Parsed:', data);
        console.log('[WS] Before handleHUDUpdate()');
        handleHUDUpdate(data);
        console.log('[WS] After handleHUDUpdate()');
    } catch(e) {
        console.error('[WS] Parse error:', e);
    }
};
```

**Add to `frontend/app.js` at line 720 (in handleHUDUpdate):**
```javascript
function handleHUDUpdate(data) {
    console.log('[HUD] Update received:', data);
    
    // ... existing code ...
    
    console.log('[HUD] State before render:', {currentPace, currentTension});
    renderHUD();
    console.log('[HUD] State after render:', {currentPace, currentTension});
}
```

**Add to `frontend/app.js` at line 303 (in renderHUD):**
```javascript
function renderHUD() {
    console.log('[RENDER] Called with pace=', currentPace);
    const w = canvas.width;
    const h = canvas.height;
    console.log('[RENDER] Canvas:', w, 'x', h);
    
    // ... rest of function ...
    
    // At end (before line 379):
    console.log('[RENDER] Complete, texture flagged');
}
```

---

## Gateway Debug Logs

**Start gateway with full logging:**
```bash
PYTHONUNBUFFERED=1 LOG_LEVEL=DEBUG python backend/gateway.py 2>&1 | tee /tmp/gateway-debug.log
```

**Watch for these messages:**
```bash
tail -f /tmp/gateway-debug.log | grep -E '\[WS\]|\[HUD\]|Broadcasting|Transcribed'
```

**Expected output:**
```
✓ HUD subscriber connected (1 total)
🎤 Transcribing ... | Pace: 130 WPM | Fillers: 5/min
📡 Broadcasting to 1 subscribers: Pace=130, Tension=0.55
```

---

## Data Flow Verification (Step by Step)

### Audio → Backend
```bash
# Check if audio is being transcribed
tail -f /tmp/gateway-debug.log | grep "Transcribed"
```
**Expected:** `✓ Transcribed: 'hello world' | Pace: 120 WPM | Fillers: 0/min`

### Backend → HUD Queue
```bash
# Check queue size (should increase when transcribing)
while true; do curl -s http://localhost:8000/health | python -m json.tool | grep hud_queue_size; sleep 1; done
```
**Expected:** hud_queue_size increases from 0 to 5+

### HUD Queue → Broadcaster
```bash
# Check broadcast logs
tail -f /tmp/gateway-debug.log | grep "📡 Broadcasting"
```
**Expected:** `📡 Broadcasting to 1 subscribers: Pace=130, Tension=0.55`

### Broadcaster → WebSocket → Browser
```javascript
// In browser console, watch for messages
console.log('WebSocket messages received:');
let msgCount = 0;
const originalOnmessage = hudWs.onmessage;
hudWs.onmessage = (event) => {
    msgCount++;
    console.log(`Message ${msgCount}:`, JSON.parse(event.data));
    originalOnmessage.call(hudWs, event);
};
```

### Browser → HUD Update
```javascript
// In browser console
console.log('Current HUD values:', {
    pace: currentPace,
    tension: currentTension,
    fillers: currentFillers
});
```

### HUD Update → Rendering
```javascript
// Force a render to test
renderHUD();
console.log('HUD rendered, check visual changes');
```

---

## Performance Checks

**WebSocket latency:**
```javascript
let lastMessageTime = 0;
hudWs.onmessage = (event) => {
    const now = Date.now();
    const latency = now - lastMessageTime;
    console.log('Message latency:', latency, 'ms');
    lastMessageTime = now;
    handleHUDUpdate(JSON.parse(event.data));
};
```

**Expected:** 100-500ms between messages (1.5s update interval)

**Render performance:**
```javascript
let frameCount = 0;
let lastTime = Date.now();
function render(time, frame) {
    frameCount++;
    if (Date.now() - lastTime > 1000) {
        console.log('FPS:', frameCount);
        frameCount = 0;
        lastTime = Date.now();
    }
    // ... rest of render ...
}
```

**Expected:** 30-60 FPS (frames per second)

---

## Sanity Checks (Run Every 5 Min)

1. **Backend alive?**
   ```bash
   curl http://localhost:8000/ && echo "✅ Backend OK" || echo "❌ Backend DOWN"
   ```

2. **Frontend connected?**
   ```bash
   curl http://localhost:8000/health | grep hud_subscribers | grep -v '"0"' && echo "✅ Frontend connected" || echo "❌ Not connected"
   ```

3. **Data flowing?**
   ```bash
   curl http://localhost:8000/health | grep hud_queue_size | grep -v '"0"' && echo "✅ Data flowing" || echo "❌ No data"
   ```

4. **No errors?**
   ```bash
   grep -i error /tmp/gateway.log | tail -5
   ```
   (Should show nothing or old errors)

---

## Emergency Restart

If everything is broken:

```bash
# Stop everything
pkill -f gateway.py
pkill -f warp_hud

# Clear state
rm -f /tmp/gateway.log

# Restart backend
cd /Users/sukritisehgal/recurte-neurolens
PYTHONUNBUFFERED=1 python backend/gateway.py &

# Wait 2 seconds
sleep 2

# Restart frontend (reload page in browser)
# Manual: Refresh page in Quest 3 or browser

# Check health
curl http://localhost:8000/health
```

---

## Success Indicators

When everything is working, you should see:

**Backend logs:**
```
✓ HUD subscriber connected (1 total)
🎤 Transcribing 'hello world' | Pace: 120 WPM | Fillers: 0/min
📡 Broadcasting to 1 subscribers: Pace=120, Tension=0.5
```

**Browser console:**
```
✓ HUD WebSocket connected
📊 HUD Update received: {pace_wpm: 120, tension: 0.5, ...}
🔄 Updating HUD with data
✏️ Calling renderHUD()
✅ HUD canvas updated
```

**Visual:**
- Numbers changing on HUD display in real-time
- Bars moving up/down as you speak
- Coaching cues updating

---

**When stuck: Check the checklist above, top to bottom!**
