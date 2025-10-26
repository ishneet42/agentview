# Quest 3 Connection Refused - Troubleshooting Guide

## Current Status

✅ **Backend Server**: Running and accessible
✅ **Port 8000**: LISTENING on all interfaces (0.0.0.0)
✅ **SSL Certificates**: Deployed and working
✅ **Local Test**: `curl https://10.0.0.26:8000/health` works from Mac
❌ **Quest 3**: Getting "connection refused"

## Root Cause Analysis

The error "10.0.0.26 refused to connect" from Quest 3 means one of these:

### 1. Network Isolation (Most Likely)
Quest 3 and Mac are on **different networks** or **network isolation is enabled** on your router.

**How to Check:**
- In Quest 3 browser, go to a site that shows your IP (like `https://whatismyipaddress.com`)
- Check if Quest 3 IP starts with `10.0.0.x` (same subnet as Mac)
- If Quest 3 shows a different subnet (like `192.168.x.x` or `172.x.x.x`), they're on different networks

**Solution:**
1. Open WiFi settings on Quest 3
2. Connect to the SAME WiFi network as your Mac
3. Verify both devices show IPs in same range (10.0.0.x)

### 2. Router AP Isolation Enabled
Some routers have "AP Isolation" or "Client Isolation" that prevents devices from talking to each other.

**Solution:**
1. Open your router admin page (usually `http://192.168.1.1` or `http://10.0.0.1`)
2. Look for "AP Isolation", "Client Isolation", or "Network Isolation"
3. **Disable** this feature
4. Restart both devices

### 3. Mac Firewall Blocking
macOS firewall might be blocking incoming connections from Quest 3.

**Solution:**
1. Go to **System Settings** → **Network** → **Firewall**
2. Click "Options"
3. Add Python to allowed apps OR disable firewall temporarily for testing
4. Alternative: Run this command:
   ```bash
   sudo /usr/libexec/ApplicationFirewall/socketfilterfw --add /opt/homebrew/Cellar/python@3.13/3.13.7/Frameworks/Python.framework/Versions/3.13/Resources/Python.app/Contents/MacOS/Python
   ```

### 4. Browser Cache Issue
Quest 3 browser might have cached the failed connection.

**Solution:**
1. In Quest 3 browser, open Settings → Privacy
2. Clear browsing data (cache, cookies)
3. Restart Quest 3 browser
4. Try again

## Step-by-Step Debugging

### Step 1: Verify Network Connectivity

On Quest 3 browser, try these URLs in order:

```
1. http://10.0.0.26:8000/health
   (Try HTTP first - if this fails, it's a network/firewall issue)

2. https://10.0.0.26:8000/health
   (Try HTTPS - if HTTP works but this fails, it's SSL)

3. https://10.0.0.26:8443/
   (Try frontend)
```

**Expected Results:**

| URL | Expected | If Fails |
|-----|----------|----------|
| HTTP :8000 | Shows JSON health data | Network/Firewall issue |
| HTTPS :8000 | SSL warning → accept → JSON | SSL cert issue |
| HTTPS :8443 | SSL warning → accept → VR app | Frontend server issue |

### Step 2: Check Quest 3 IP Range

In Quest 3 browser console (F12), run:
```javascript
fetch('https://api.ipify.org?format=json')
  .then(r => r.json())
  .then(d => console.log('Quest 3 IP:', d.ip));
```

Or visit: `https://whatismyipaddress.com`

**Compare with Mac IP**: 10.0.0.26

- ✅ **Same subnet** (both 10.0.0.x): Network should work
- ❌ **Different subnet**: Not on same network - reconnect Quest 3 to correct WiFi

### Step 3: Ping Test

On your Mac, check if Quest 3 is reachable:

```bash
# First, find Quest 3 IP from Step 2
ping <QUEST3_IP>
```

- ✅ **Replies received**: Network path exists
- ❌ **Request timeout**: Network isolation or different networks

### Step 4: Port Test

From Mac, verify port 8000 is open:

```bash
nc -zv 10.0.0.26 8000
```

Expected: `Connection to 10.0.0.26 port 8000 [tcp/*] succeeded!`

### Step 5: Test from Another Device

Use your phone or another computer on the SAME WiFi:

```
https://10.0.0.26:8000/health
```

- ✅ **Works**: Quest 3 has specific issue
- ❌ **Fails**: Mac firewall or network issue

## Quick Fixes to Try

### Fix 1: Temporarily Disable Mac Firewall
```bash
# Check status
sudo /usr/libexec/ApplicationFirewall/socketfilterfw --getglobalstate

# Disable (TESTING ONLY)
sudo /usr/libexec/ApplicationFirewall/socketfilterfw --setglobalstate off

# Test connection from Quest 3

# Re-enable after testing
sudo /usr/libexec/ApplicationFirewall/socketfilterfw --setglobalstate on
```

### Fix 2: Use Different Port
If port 8000 is blocked, try a different port:

In `backend/gateway.py`, change:
```python
port = int(os.getenv("PORT", "8080"))  # Instead of 8000
```

Then update frontend `app.js`:
```javascript
const GATEWAY_URL = `wss://10.0.0.26:8080`;  # Instead of 8000
```

### Fix 3: Connect Both to Mobile Hotspot
Create a mobile hotspot from your phone, connect both Mac and Quest 3 to it. This bypasses router isolation.

## Current Server Status (Verified Working)

```bash
# Backend is running:
✅ Process ID: 16357
✅ Listening on: 0.0.0.0:8000 (all interfaces)
✅ SSL: Enabled with valid certificates
✅ Health check: Returns HTTP 200

# Test from Mac terminal:
curl -k https://10.0.0.26:8000/health
# Result: {"status":"healthy",...}  ✅ WORKS
```

## Most Likely Solution

Based on your history of IP changes (10.0.6.17 → 172.20.10.7 → 10.0.0.26), it seems your **Quest 3 keeps connecting to different networks**.

**SOLUTION**:
1. On Quest 3: Settings → WiFi
2. **Forget ALL WiFi networks**
3. Connect ONLY to the WiFi your Mac is on (the one giving 10.0.0.x IPs)
4. In Quest 3 browser → Settings → verify IP is 10.0.0.x (not 172.x or 192.168.x)
5. Try `http://10.0.0.26:8000/health` first (no HTTPS)
6. If HTTP works, try HTTPS and accept certificate

## Need More Help?

Check the backend logs while trying to connect:
```bash
tail -f /Users/sukritisehgal/recurte-neurolens/backend/gateway.log
```

If Quest 3 successfully connects, you'll see:
```
🔌 AUDIO WebSocket connection attempt from <QUEST3_IP>
✅ AUDIO WebSocket CONNECTED from <QUEST3_IP>
```

If you see nothing, Quest 3 requests aren't reaching the server = network issue.
