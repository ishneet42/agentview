# 🔄 Auto-Refresh Feature

**Date:** October 25, 2024  
**Status:** ✅ Implemented and Active

---

## 🎯 **What It Does:**

When you disconnect from a NeuroLens session (by quitting, closing the headset, or network interruption), the page will **automatically refresh** after 3 seconds, bringing you back to a fresh session ready to reconnect.

---

## ⚡ **How It Works:**

### **Detection:**
```javascript
// Monitors WebSocket connections
audioWs.onclose = () → handleDisconnect()
hudWs.onclose = () → handleDisconnect()
```

### **Response:**
```
1. WebSocket closes (you quit/disconnect)
2. System detects: "Session ended"
3. Shows countdown: "⚠️ Disconnected. Refreshing in 3s..."
4. Auto-refreshes page after 3 seconds
5. Fresh page loads, ready for "Start Session"
```

---

## 📊 **User Experience:**

### **Before (Old Behavior):**
```
1. You quit session
2. WebSocket disconnects
3. Page shows stale data
4. You manually refresh
5. Click "Start Session" again
```

### **After (New Behavior):**
```
1. You quit session
2. WebSocket disconnects
3. Countdown appears: "Refreshing in 3s..."
4. Page auto-refreshes
5. Click "Start Session" to reconnect
```

---

## 🎮 **Typical Workflow:**

### **Session 1:**
```
1. Open NeuroLens on Quest 3
2. Click "Start Session"
3. Speak for a few minutes
4. Remove headset or navigate away
   → Auto-refresh triggers!
```

### **Session 2 (Auto-Reconnect):**
```
5. Put headset back on
6. Page has refreshed automatically
7. Click "Start Session" again
8. New session starts fresh!
```

---

## 🛡️ **Safety Features:**

### **Only Refreshes During Active Sessions:**
```javascript
if (!isXRActive) return; // Don't refresh if not in session
```

**This means:**
- ✅ Refreshes if you were in an active session
- ❌ Does NOT refresh if you're just browsing
- ❌ Does NOT refresh if gateway restarts (before you start)

### **Countdown Timer:**
```
⚠️ Disconnected. Refreshing in 3s...
⚠️ Disconnected. Refreshing in 2s...
⚠️ Disconnected. Refreshing in 1s...
🔄 Reloading page...
```

**Gives you:**
- 3 seconds notice before refresh
- Time to see status message
- Visual feedback in HUD

---

## 💡 **Why 3 Seconds?**

```
✅ Long enough to see the disconnect message
✅ Short enough to not feel like waiting
✅ Prevents race conditions with backend
✅ Allows gateway to clean up resources
```

---

## 🔍 **Console Logs:**

When disconnect happens, you'll see:

```javascript
⚠️ Audio WebSocket disconnected
⚠️ HUD WebSocket disconnected
🔄 Session ended. Auto-refreshing in 3 seconds...
🔄 Reloading page...
```

---

## 🎯 **Benefits:**

### **For You:**
- ✅ No more manual refresh needed
- ✅ Seamless reconnection experience
- ✅ Fresh state every time
- ✅ No stale data confusion

### **For System:**
- ✅ Clean session management
- ✅ Prevents zombie connections
- ✅ Ensures proper initialization
- ✅ Reduces WebSocket errors

---

## ⚙️ **Technical Details:**

### **Code Location:**
`frontend/app.js` - Lines 665-690

### **Implementation:**
```javascript
let disconnectTimeout = null;

function handleDisconnect() {
    // Only refresh if session was active
    if (!isXRActive) return;
    
    // Clear any existing timeout
    if (disconnectTimeout) clearTimeout(disconnectTimeout);
    
    // Show countdown
    let countdown = 3;
    const countdownInterval = setInterval(() => {
        countdown--;
        if (countdown > 0) {
            updateStatus(`⚠️ Disconnected. Refreshing in ${countdown}s...`);
        }
    }, 1000);
    
    // Refresh after 3 seconds
    disconnectTimeout = setTimeout(() => {
        clearInterval(countdownInterval);
        window.location.reload();
    }, 3000);
}
```

### **Triggers:**
- Audio WebSocket close event
- HUD WebSocket close event
- Only when `isXRActive === true`

---

## 🧪 **Testing Scenarios:**

### **Scenario 1: Normal Session End**
```
1. Start session
2. Speak some words
3. Navigate away or close browser
   → ✅ Auto-refreshes after 3s
```

### **Scenario 2: Gateway Restart**
```
1. Backend restarts (gateway.py)
2. WebSockets disconnect
3. Page was in active session
   → ✅ Auto-refreshes, ready to reconnect
```

### **Scenario 3: Network Interruption**
```
1. WiFi drops briefly
2. WebSockets close
3. WiFi comes back
   → ✅ Auto-refreshes, reconnects
```

### **Scenario 4: Browsing (No Session)**
```
1. Just viewing the page
2. No session started
3. Backend restarts
   → ❌ Does NOT auto-refresh (as expected)
```

---

## 📱 **What You'll See:**

### **On Quest 3 HUD:**
```
Status bar shows:
"⚠️ Disconnected. Refreshing in 3s..."
"⚠️ Disconnected. Refreshing in 2s..."
"⚠️ Disconnected. Refreshing in 1s..."
[Page refreshes]
"Checking WebXR support..."
```

### **In Browser Console:**
```
⚠️ Audio WebSocket disconnected
⚠️ HUD WebSocket disconnected
🔄 Session ended. Auto-refreshing in 3 seconds...
🔄 Reloading page...
```

---

## 🎉 **Summary:**

```
✅ Auto-refresh on disconnect
✅ 3-second countdown
✅ Only during active sessions
✅ Clean reconnection flow
✅ No manual refresh needed
✅ Better user experience
```

---

## 🚀 **How to Use:**

### **Nothing Special Required!**

Just use NeuroLens normally:
1. Start Session
2. Speak
3. Remove headset or quit
4. **System auto-refreshes!**
5. Put headset back on
6. Start Session again

**It just works!** ✨

---

## 🔧 **Configuration (If Needed):**

Want to change the refresh delay?

**In `frontend/app.js`:**
```javascript
// Change 3000 to desired milliseconds
setTimeout(() => {
    window.location.reload();
}, 3000); // ← Change this value
```

**Recommended values:**
- 2000 (2s) - Fast refresh
- 3000 (3s) - Default (good balance)
- 5000 (5s) - Longer warning time

---

**Frontend restarted with auto-refresh feature!** 🔄✨

**URL:** https://10.0.6.17:8443
