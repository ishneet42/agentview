# 🔧 Quest 3 Cannot Reach Mac - Troubleshooting Guide

## Current Status
- ✅ **Backend Gateway**: Running on port 8000
- ✅ **Frontend HTTPS Server**: Running on port 8443
- ✅ **Mac IP**: 10.0.6.17
- ❌ **Quest 3**: Cannot connect to Mac

---

## Root Cause
Your Quest 3 and Mac are likely on **different networks** or network segments that can't communicate.

---

## Solution 1: Connect Mac to WiFi (Easiest)

### Step 1: Connect Mac to Same WiFi as Quest 3
1. On your Mac, click the WiFi icon in menu bar
2. Connect to the **same WiFi network** your Quest 3 is using
3. Make sure it connects successfully

### Step 2: Find Your New Mac IP
Run this in terminal:
```bash
ifconfig en0 | grep "inet " | grep -v 127.0.0.1 | awk '{print $2}'
```

Or check all interfaces:
```bash
ifconfig | grep "inet " | grep -v 127.0.0.1 | awk '{print $2}'
```

### Step 3: Update Quest 3 URL
In your Quest 3 browser, go to:
```
https://[NEW_MAC_IP]:8443/
```

Example: If new IP is `192.168.1.105`:
```
https://192.168.1.105:8443/
```

---

## Solution 2: Use HTTP Instead of HTTPS

The HTTPS server might have issues. Let me start an HTTP server instead.

### Start HTTP Server on Port 5500:
```bash
cd /Users/sukritisehgal/recurte-neurolens/frontend
python3 -m http.server 5500
```

### Then in Quest 3 browser:
```
http://10.0.6.17:5500/
```

**Note**: WebXR requires HTTPS, so this is just for testing connectivity. If HTTP works but HTTPS doesn't, we know it's an SSL certificate issue.

---

## Solution 3: Check Network Segment

### On Mac, check your network details:
```bash
ifconfig en0
```

Look for:
- **inet**: Your IP (e.g., 10.0.6.17)
- **netmask**: Network mask (e.g., 0xffffe000)
- **broadcast**: Network broadcast address

### On Quest 3:
1. Go to Settings → WiFi
2. Click the (i) icon next to your WiFi network
3. Check the IP address
4. Compare with Mac's IP - first 3 numbers should match

**Example**:
- ✅ Mac: 192.168.1.105, Quest: 192.168.1.234 (SAME network)
- ❌ Mac: 10.0.6.17, Quest: 192.168.1.234 (DIFFERENT networks)

---

## Solution 4: Use ngrok for Public Tunnel

If local network won't work, create a public URL:

### Install ngrok:
```bash
brew install ngrok
```

### Start tunnel to your frontend:
```bash
ngrok http https://localhost:8443
```

This will give you a public URL like:
```
https://abc123.ngrok.io
```

Use this URL in your Quest 3 browser!

**Pros**: Works from anywhere, no network configuration needed
**Cons**: Requires internet, slight latency increase

---

## Solution 5: Disable Mac Network Isolation

Some networks have "Client Isolation" enabled which prevents devices from talking to each other.

### Check if it's your router:
1. Can you ping your Mac from another device on WiFi?
2. Try from your phone:
   - Open Safari on iPhone
   - Go to `http://10.0.6.17:8443`
   - Does it load?

If your phone can't connect either, the router is blocking device-to-device communication.

**Fix**: Log into your router settings and disable "AP Isolation" or "Client Isolation"

---

## Quick Tests to Run NOW

### Test 1: Can Quest 3 ping other devices?
In Quest 3, try accessing any other local device to verify it can reach local network.

### Test 2: Can Mac see Quest 3?
If you know your Quest 3's IP address, try:
```bash
ping [QUEST_IP]
```

### Test 3: Simple HTTP test
```bash
cd /Users/sukritisehgal/recurte-neurolens/frontend
python3 -m http.server 9999
```

Then in Quest 3 browser:
```
http://10.0.6.17:9999/
```

If this works, the issue is with the HTTPS server or SSL certificates.

---

## What to Tell Me

To help diagnose further, please tell me:

1. **What WiFi network is your Quest 3 connected to?**
2. **What is your Quest 3's IP address?** (Settings → WiFi → click network → look for IP)
3. **What exact error do you see when trying to connect?**
   - "This site can't be reached"
   - "Connection timed out"
   - "Certificate error"
   - "ERR_CONNECTION_REFUSED"
4. **Can you access http://10.0.6.17:8443 from your Mac's browser?** (Run: `open http://10.0.6.17:8443`)

---

## Current Server Status

**Gateway (WebSocket)**: https://10.0.6.17:8000 ✅
**Frontend (VR App)**: https://10.0.6.17:8443 ✅

Both are running and accessible from your Mac. The issue is network connectivity between Quest 3 and Mac.

---

## Recommended Next Step

**Try this first**:
1. Connect your Mac to the same WiFi network as Quest 3
2. Find your new IP address
3. Try accessing with new IP in Quest 3

This is the simplest and most reliable solution! 🎯
