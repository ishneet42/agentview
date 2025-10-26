# Real-Time Mode vs Demo Mode - HUD Update Analysis

## Problem Statement
In **demo mode**, HUD updates appear continuously every 1.5 seconds.
In **real-time mode**, HUD updates only appear when speaking into the microphone.

## Root Cause

### Demo Mode Behavior (WORKS)
```python
# gateway.py line 191-252
async def demo_data_generator():
    while True:
        # Generate simulated data
        demo_data = { ...metrics... }

        # Send to HUD queue CONTINUOUSLY
        await hud_data_queue.put(demo_data)  # Line 248

        await asyncio.sleep(1.5)  # Every 1.5 seconds
```

**Result:** HUD updates every 1.5 seconds regardless of audio input.

---

### Real-Time Mode Behavior (ISSUE)
```python
# gateway.py line 259-407
async def real_time_audio_processor():
    while True:
        # WAITS for audio chunk
        audio_chunk = await audio_queue.get()  # Line 297 - BLOCKS!

        # Process with Groq
        result = await groq_stt.process_chunk(pcm_data)

        # Only if speech detected
        if result and result["text"]:
            # Calculate metrics
            hud_data = { ...metrics... }

            # Send to HUD queue ONLY WHEN SPEECH DETECTED
            await hud_data_queue.put(hud_data)  # Line 390
```

**Result:** HUD only updates when:
1. Microphone captures audio
2. Audio sent via WebSocket to backend
3. Groq transcribes the speech
4. Metrics calculated and sent to HUD

**If you're silent or microphone isn't working:** NO UPDATES!

---

## Why This Happens

### Audio Queue Blocking
```python
audio_chunk = await audio_queue.get()  # Line 297
```

This line **BLOCKS** (waits) until audio data arrives. If no audio is being captured:
- The queue is empty
- The function waits indefinitely
- No HUD updates are sent

### Conditional HUD Update
```python
if result and result["text"]:  # Line 303
    # ... only send HUD update if text was transcribed
    await hud_data_queue.put(hud_data)  # Line 390
```

Even if audio arrives, HUD only updates when Groq successfully transcribes speech.

---

## Comparison Table

| Feature | Demo Mode | Real-Time Mode |
|---------|-----------|----------------|
| **Update Frequency** | Every 1.5s (continuous) | Only when speaking |
| **Audio Required** | No | Yes |
| **Microphone** | Not used | Required |
| **Data Source** | Random simulation | Groq Whisper STT |
| **HUD Updates** | Always visible | Only during speech |
| **Idle Behavior** | Continues updating | Freezes until speech |

---

## Solutions

### Solution 1: Send Periodic "Idle" Updates (Recommended)
Modify `real_time_audio_processor()` to send HUD updates even when no speech is detected.

**Add a timeout to audio_queue.get():**
```python
try:
    # Wait for audio with 2-second timeout
    audio_chunk = await asyncio.wait_for(audio_queue.get(), timeout=2.0)
    # ... process audio ...
except asyncio.TimeoutError:
    # No audio received, send last known metrics
    await hud_data_queue.put({
        "pace_wpm": current_metrics["pace_wpm"],
        "tension": current_metrics["tension"],
        "trigger_rate_per_min": current_metrics["trigger_rate_per_min"],
        "pause_ratio": current_metrics["pause_ratio"],
        "suggestions": last_suggestions,
        "next_questions": last_questions
    })
```

**Benefits:**
- HUD updates every 2 seconds (even when silent)
- Shows last known metrics during pauses
- Same visual behavior as demo mode
- No data loss

---

### Solution 2: Separate HUD Update Task
Create a separate background task that sends HUD updates independently.

```python
async def hud_updater():
    """Send HUD updates every 1.5 seconds using latest metrics"""
    while True:
        await hud_data_queue.put({
            "pace_wpm": current_metrics["pace_wpm"],
            "tension": current_metrics["tension"],
            ...
        })
        await asyncio.sleep(1.5)

# In startup:
asyncio.create_task(hud_updater())
```

**Benefits:**
- Consistent update rate like demo mode
- Decoupled from audio processing
- Always shows current metrics

**Drawbacks:**
- Need to share `current_metrics` state
- Slightly more complex

---

### Solution 3: Hybrid Approach
Combine both: process audio when available, send periodic updates when idle.

```python
async def real_time_audio_processor():
    last_hud_update = time.time()

    while True:
        try:
            # Try to get audio with timeout
            audio_chunk = await asyncio.wait_for(
                audio_queue.get(),
                timeout=1.5
            )

            # Process audio and update HUD
            # ... existing code ...
            last_hud_update = time.time()

        except asyncio.TimeoutError:
            # Send periodic update if no audio for 1.5s
            if time.time() - last_hud_update >= 1.5:
                await hud_data_queue.put(current_hud_data)
                last_hud_update = time.time()
```

---

## Current Workaround

**To see HUD updates in real-time mode:**
1. Make sure microphone is working
2. Speak continuously
3. HUD will update after each utterance
4. During silence, HUD shows last values (frozen)

**To test if system is working:**
1. Check backend logs for: "✓ Transcribed: '...'"
2. If you see transcriptions, real-time mode IS working
3. HUD freezing during silence is expected behavior

---

## Recommended Fix

**Implement Solution 1** (timeout with idle updates):

**Location:** `/Users/sukritisehgal/recurte-neurolens/backend/gateway.py`
**Line:** 297
**Change from:**
```python
audio_chunk = await audio_queue.get()
```

**Change to:**
```python
try:
    audio_chunk = await asyncio.wait_for(audio_queue.get(), timeout=2.0)
except asyncio.TimeoutError:
    # No audio - send idle update with last metrics
    await hud_data_queue.put({
        "pace_wpm": current_metrics["pace_wpm"],
        "tension": current_metrics["tension"],
        "trigger_rate_per_min": current_metrics["trigger_rate_per_min"],
        "pause_ratio": current_metrics["pause_ratio"],
        "suggestions": last_suggestions,
        "next_questions": last_questions
    })
    continue  # Go back to waiting for audio
```

This will make real-time mode behave like demo mode (continuous HUD updates) while still processing real speech!

---

## Summary

**The real-time mode code is NOT broken** - it's working as designed:
- ✅ Processes audio with Groq Whisper
- ✅ Calculates metrics correctly
- ✅ Sends to HUD queue
- ✅ Logs conversations

**The "problem" is by design:**
- Real-time mode only updates during speech
- Demo mode updates continuously
- This is intentional but can feel "frozen" during pauses

**Fix:** Add timeout-based idle updates to maintain continuous HUD refresh rate.
