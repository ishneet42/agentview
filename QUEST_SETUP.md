# 🎮 Quest 3 Setup Guide - Recurte NeuroLens

**Quick guide to run the project on your Meta Quest 3**

---

## ⚡ Quick Start (5 Steps)

### Step 1: Verify Mac Server is Running

The frontend server should already be running. Verify:

```bash
# Check if server is running
curl http://localhost:5500

# If not running, start it:
cd /Users/sukritisehgal/recurte-neurolens/frontend
python3 -m http.server 5500
```

**Expected output:** HTML content from index.html

---

### Step 2: Get Your Mac's IP Address

Your Mac's IP is: **10.0.0.195**

To verify or get current IP:
```bash
ifconfig | grep "inet " | grep -v 127.0.0.1 | awk '{print $2}' | head -1
```

---

### Step 3: Ensure Same WiFi Network

**CRITICAL:** Quest 3 and Mac must be on the same WiFi network.

**Check Mac's WiFi:**
```bash
networksetup -getairportnetwork en0
```

**Check Quest 3's WiFi:**
- In Quest, go to: Quick Settings → WiFi
- Note the network name
- **Must match Mac's network!**

---

### Step 4: Open Quest 3 Browser

1. **Put on your Quest 3 headset**

2. **Open Browser app:**
   - Press **Meta button** (right controller)
   - Navigate to **App Library**
   - Select **Browser** (globe icon)

   **OR use voice:**
   - Say: **"Hey Meta, open browser"**

3. **In the browser's address bar, type:**
   ```
   http://10.0.0.195:5500/debug.html
   ```

4. **Press Enter/Go**

---

### Step 5: What You'll See

**Debug Page Will Show:**

✅ **If Working:**
- "✓ navigator.xr found!"
- "immersive-vr supported: true"
- **Green "Start VR Session" button** (enabled)

❌ **If Not Working:**
- "navigator.xr is undefined"
- Error messages about WebXR
- See troubleshooting below

---

## 🎯 Test URLs (Try in Order)

### URL 1: Debug Mode (Recommended First)
```
http://10.0.0.195:5500/debug.html
```
**Purpose:** Shows detailed WebXR diagnostics

### URL 2: WebXR Test
```
http://10.0.0.195:5500/test-webxr.html
```
**Purpose:** Tests WebXR support with detailed info

### URL 3: Main App
```
http://10.0.0.195:5500/index.html
```
**Purpose:** Full app (try after debug works)

### URL 4: Using Hostname (Alternative)
```
http://Sukritis-Laptop.local:5500/debug.html
```
**Purpose:** If IP doesn't work, try hostname

---

## 🛠️ Troubleshooting

### Problem: "WebXR not supported"

**Solution 1: Enable WebXR Flags**

1. In Quest browser, go to:
   ```
   chrome://flags
   ```

2. Search for: **"WebXR"**

3. Enable:
   - ✅ **WebXR Incubations**
   - ✅ **WebXR Device API** (if present)

4. **Relaunch** browser (button at bottom)

5. Try debug.html again

---

**Solution 2: Update Quest Firmware**

1. Take off headset
2. Settings → System → Software Update
3. Install updates
4. Restart Quest 3
5. Try again

---

**Solution 3: Check Browser Permissions**

1. In Quest browser: Menu (⋮) → Settings
2. Site Settings → Permissions
3. Ensure **"VR/AR"** is allowed
4. Ensure **"Microphone"** is allowed

---

### Problem: Can't Connect to Mac

**Check 1: Firewall**
```bash
# On Mac, temporarily disable firewall:
# System Preferences → Security & Privacy → Firewall → Turn Off

# Or allow port 5500:
# Firewall Options → Add python3
```

**Check 2: Same WiFi**
```bash
# On Mac, verify network:
networksetup -getairportnetwork en0

# On Quest: Quick Settings → WiFi
# Must match!
```

**Check 3: Ping Test**

On Mac, find Quest's IP and ping:
```bash
# This won't work easily, but you can verify Mac is reachable
# by accessing the URL from Quest browser
```

---

### Problem: Page Loads but Button Disabled

**This means:**
- ✅ Network connection works
- ❌ WebXR not detected

**Try:**
1. Enable WebXR flags (see Solution 1 above)
2. Update Quest firmware
3. Check browser console (if accessible)

---

## 🎬 Demo Flow (Once Working)

### 1. Start on Debug Page
```
http://10.0.0.195:5500/debug.html
```

### 2. Verify Green Checkmarks
- ✓ navigator.xr found
- ✓ immersive-vr supported

### 3. Click "Start VR Session"
- Should enter VR mode for 5 seconds
- Tests that VR works

### 4. Go to Main App
```
http://10.0.0.195:5500/index.html
```

### 5. Click "Start Session"
- Allow microphone when prompted
- Enter VR mode
- See floating HUD billboard

---

## 🎤 Full System with Backend

**Currently:** Only frontend is running (static demo)

**To enable live features** (mic, real-time updates):

### Option A: Docker (Recommended)

```bash
# On Mac:
# 1. Install Docker Desktop
# 2. Start Docker Desktop
# 3. Run:
cd /Users/sukritisehgal/recurte-neurolens
docker-compose up -d

# 4. Verify:
curl http://localhost:8000

# 5. Then on Quest:
http://10.0.0.195:5500/index.html
```

### Option B: Python 3.12

```bash
# On Mac:
brew install python@3.12
cd /Users/sukritisehgal/recurte-neurolens
python3.12 -m venv venv312
source venv312/bin/activate
pip install -r backend/requirements.txt

# Run gateway:
python backend/gateway.py

# In new terminal, run agents:
source venv312/bin/activate
python run_agents.py
```

---

## 📊 What Works Now vs. With Backend

### ✅ **Now (Frontend Only):**
- See UI/interface
- Test WebXR detection
- View HUD design
- Demo VR mode

### 🚀 **With Backend Running:**
- ✅ Real microphone capture
- ✅ Live speech-to-text
- ✅ Real-time Pace calculation
- ✅ Real-time Tension scoring
- ✅ Dynamic coaching cues
- ✅ 60s recovery sparkline
- ✅ Full agent pipeline

---

## 🎯 Right Now - Try This!

### In Quest 3 Browser:

1. **Type this URL:**
   ```
   http://10.0.0.195:5500/debug.html
   ```

2. **Read the diagnostics**

3. **Report back what you see:**
   - Does it say "navigator.xr found"?
   - Is the Start button enabled?
   - Any error messages?

---

## 📱 Quick Reference Card

**Mac IP:** `10.0.0.195`

**URLs to try:**
1. `http://10.0.0.195:5500/debug.html` ← Start here
2. `http://10.0.0.195:5500/test-webxr.html`
3. `http://10.0.0.195:5500/index.html`

**If URLs don't work:**
- Check same WiFi
- Check firewall
- Try: `http://Sukritis-Laptop.local:5500/debug.html`

**Enable WebXR:**
- Go to: `chrome://flags`
- Enable: "WebXR Incubations"
- Relaunch browser

---

## ✅ Success Checklist

- [ ] Frontend server running on Mac (port 5500)
- [ ] Quest 3 and Mac on same WiFi
- [ ] Can access debug.html from Quest browser
- [ ] "navigator.xr found" message appears
- [ ] "Start VR Session" button is enabled
- [ ] Clicking button enters VR mode
- [ ] Ready for main app!

---

**Need help?** Share what you see on the debug page and we'll troubleshoot! 🎮
