# SSL Certificate Setup Guide for Quest 3

## The Problem with SSL Certificates

Quest 3 browsers **cannot automatically accept self-signed SSL certificates** for security reasons. You must manually accept them each time, OR follow this guide for a better solution.

## ✅ Solutions Implemented

### Solution 1: Certificate Installation Page (EASIEST)

I've created a dedicated page to streamline certificate acceptance:

**URL**: `https://10.0.0.26:8443/install-cert.html`

**Steps:**
1. Open Quest 3 browser
2. Go to `https://10.0.0.26:8443/install-cert.html`
3. Follow the step-by-step instructions on the page
4. Click buttons to accept both frontend (8443) and backend (8000) certificates
5. Test the connection
6. Done! Certificates are remembered for this browser session

### Solution 2: Manual Certificate Acceptance (FAST)

If you know what you're doing, just visit these two URLs in Quest 3 browser and accept the warnings:

1. **Frontend**: `https://10.0.0.26:8443/` - Accept certificate
2. **Backend**: `https://10.0.0.26:8000/health` - Accept certificate

That's it! Now both WebSockets will connect.

### Solution 3: Pre-Accept Certificates (AUTOMATED)

The certificate installation page includes a "Test Connection" button that automatically verifies both certificates are working.

## Certificate Details

**Location**: `/Users/sukritisehgal/recurte-neurolens/certs/`
- `cert.pem` - SSL certificate (2KB)
- `key.pem` - Private key (3.2KB)

**Properties:**
- Valid for: 365 days
- Subject: CN=10.0.0.26, O=NeuroLens
- Subject Alternative Names:
  - IP: 10.0.0.26
  - IP: 127.0.0.1
  - DNS: localhost

**Both servers now use the SAME certificates:**
- Backend (port 8000): `/backend/cert.pem` and `/backend/key.pem`
- Frontend (port 8443): `/frontend/cert.pem` and `/frontend/key.pem`

## Why Two Certificates Are Needed

1. **Frontend Certificate (port 8443)**: For the VR web app HTML/JS/CSS
2. **Backend Certificate (port 8000)**: For WebSocket connections (`wss://`)

The browser treats these as separate origins, so BOTH must be accepted.

## How to Check If Certificates Are Working

### Method 1: Backend Logs

Watch for these messages when you connect:

```bash
tail -f /Users/sukritisehgal/recurte-neurolens/backend/gateway.log
```

**Success looks like:**
```
🔌 AUDIO WebSocket connection attempt from 10.0.0.26
✅ AUDIO WebSocket CONNECTED from 10.0.0.26
🔌 HUD WebSocket connection attempt from 10.0.0.26
✅✅✅ HUD WebSocket CONNECTED from 10.0.0.26! Total subscribers: 1 ✅✅✅
📡 Broadcasting to 1 subscribers: Pace=0, Tension=0.5, Fillers=0
```

**Failure looks like:**
```
📡 Broadcasting to 0 subscribers: Pace=0, Tension=0.5, Fillers=0
⚠️ NO SUBSCRIBERS - Data ready but no clients connected to receive it!
```

### Method 2: Quest 3 Browser Console

Open browser developer tools (F12) and look for:

**Success:**
```
==================== WEBSOCKET CONNECTION STATUS ====================
🔌 Step 1: Connecting AUDIO WebSocket to: wss://10.0.0.26:8000/ws/audio
✅✅✅ AUDIO WebSocket CONNECTED SUCCESSFULLY! ✅✅✅
🔌 Step 2: Connecting HUD WebSocket to: wss://10.0.0.26:8000/ws/hud
✅✅✅ HUD WebSocket CONNECTED SUCCESSFULLY! ✅✅✅
🎉🎉🎉 BOTH WEBSOCKETS CONNECTED! SYSTEM READY! 🎉🎉🎉
```

**Failure:**
```
❌❌❌ HUD WebSocket ERROR! ❌❌❌
   This usually means:
   1. SSL certificate not accepted for backend (port 8000)
   2. Backend server not running
   3. Network connectivity issue
```

## Troubleshooting

### Problem: "NET::ERR_CERT_AUTHORITY_INVALID"

**Solution**: This is expected for self-signed certificates. Click "Advanced" → "Proceed anyway"

### Problem: HUD WebSocket Fails But Audio Connects

**Solution**: You accepted the frontend certificate (8443) but not the backend (8000). Visit `https://10.0.0.26:8000/health` and accept that too.

### Problem: Certificates Expire or IP Changes

**Regenerate certificates:**
```bash
cd /Users/sukritisehgal/recurte-neurolens/certs
openssl req -x509 -newkey rsa:4096 -keyout key.pem -out cert.pem -days 365 -nodes \
  -subj "/C=US/ST=California/L=SF/O=NeuroLens/CN=<NEW_IP>" \
  -addext "subjectAltName=IP:<NEW_IP>,IP:127.0.0.1,DNS:localhost"

# Copy to backend and frontend
cp cert.pem ../backend/
cp key.pem ../backend/
cp cert.pem ../frontend/
cp key.pem ../frontend/
```

Replace `<NEW_IP>` with your new IP address.

## Future Improvements

For production, consider:
1. **Let's Encrypt**: Free trusted certificates (requires domain name)
2. **mDNS/Bonjour**: Use `neurolens.local` instead of IP addresses
3. **Certificate Installation on Quest 3**: Advanced users can install the CA certificate system-wide (requires adb)

## Quick Reference

**Certificate Installation Page**: `https://10.0.0.26:8443/install-cert.html`

**Manual URLs to Accept**:
- Frontend: `https://10.0.0.26:8443/`
- Backend: `https://10.0.0.26:8000/health`

**Certificate Locations**:
- Generated: `/Users/sukritisehgal/recurte-neurolens/certs/`
- Backend: `/Users/sukritisehgal/recurte-neurolens/backend/*.pem`
- Frontend: `/Users/sukritisehgal/recurte-neurolens/frontend/*.pem`

---

**Note**: SSL certificate acceptance is a one-time-per-session process. Once accepted, Quest 3 remembers the certificates until you close the browser or restart the headset.
