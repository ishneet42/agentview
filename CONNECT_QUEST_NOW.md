# 🎮 Connect Your Quest 3 to Live Backend - NOW!

**The backend is running and ready!**

---

## ✅ What's Running:

1. ✅ **Gateway** on port 8000 (WebSocket ready)
2. ✅ **Frontend** on port 8443 (HTTPS - required for WebXR)
3. ✅ **7 uAgents** all operational

---

## 🚀 EXACT STEPS FOR QUEST 3:

### **In Your Quest 3 Browser, Type:**

```
https://10.0.6.17:8443/index-backend.html
```

**IMPORTANT:**
- Use `https://` (required for WebXR APIs)
- Port `8443` (HTTPS server)
- You'll see a **security warning** - this is normal for self-signed certificates
- Click **"Advanced"** → **"Proceed to 10.0.6.17 (unsafe)"**

---

## 📋 What Will Happen:

1. **Page loads** → "Checking WebXR support..."
2. **Quick check** → "✓ Ready! Click Start Session."
3. **Page shows:** Green text "✓ Live Backend Mode: Real metrics from server"
4. **Click button** → "Connecting to backend..."
5. **Backend connects** → "✓ Backend connected! Entering VR..."
6. **Enter VR** → You see the HUD with LIVE backend data!

---

## ⚠️ If You Still See "Backend connection failed":

### **Check 1: Same WiFi**
Quest 3 and Mac must be on same network

### **Check 2: Gateway Running**
```bash
curl http://10.0.0.195:8000/
```
Should return JSON with "Recurte NeuroLens Gateway"

### **Check 3: Firewall**
Mac firewall might be blocking port 8000
- System Preferences → Security & Privacy → Firewall
- Allow incoming connections

### **Check 4: Try Direct IP**
In Quest browser console (if accessible), check for errors

---

## 🔧 Backend Status Check:

```bash
# On Mac terminal:
cd /Users/sukritisehgal/recurte-neurolens

# Check all services running:
docker-compose ps

# Check gateway logs:
docker-compose logs gateway | tail -20

# Test gateway:
curl http://localhost:8000/
```

---

## 📊 What You'll See in VR:

**With Live Backend:**
- HUD updates from server every 1-2 seconds
- WebSocket connection active
- Real metric calculations from agents
- Dynamic coaching based on 3×3 matrix

The metrics will still be simulated (since microphone audio processing needs more setup), but they're coming from the **real backend pipeline** through all 7 agents!

---

## 🎯 THE URL AGAIN:

```
https://10.0.6.17:8443/index-backend.html
```

**Not:**
- ~~http://10.0.6.17:5500/...~~ (HTTP won't work - WebXR needs HTTPS)
- ~~http://10.0.0.195:5500/index-fixed.html~~ (old IP, demo mode)

**Correct:**
- ✅ `https://10.0.6.17:8443/index-backend.html`

---

## 💡 Quick Test Before Quest:

**On your Mac browser, open:**
```
https://localhost:8443/index-backend.html
```

You'll see a security warning - click **"Show Details"** → **"visit this website"**

Then you should see:
- "✓ Live Backend Mode: Real metrics from server" (green)
- Green "Start Session" button (may be grayed out on Mac - needs VR headset)

If this works on Mac, it will work on Quest!

---

**Try it now in Quest 3!** 🎮
