#!/usr/bin/env python3
"""
Simplified Backend for Demo
Works without complex dependencies
Provides simulated but realistic metrics
"""
import asyncio
import json
import ssl
from datetime import datetime
from aiohttp import web
import random

# State
active_connections = set()

async def websocket_audio(request):
    """Handle audio WebSocket (receive from Quest)"""
    ws = web.WebSocketResponse()
    await ws.prepare(request)

    print("✓ Quest audio connected")

    try:
        async for msg in ws:
            if msg.type == web.WSMsgType.BINARY:
                # Received audio data from Quest
                # In full version, this would go to Deepgram
                print(f"  Received {len(msg.data)} bytes of audio")
    except Exception as e:
        print(f"Audio error: {e}")
    finally:
        print("✗ Quest audio disconnected")

    return ws


async def websocket_hud(request):
    """Handle HUD WebSocket (send to Quest)"""
    ws = web.WebSocketResponse()
    await ws.prepare(request)

    active_connections.add(ws)
    print(f"✓ HUD client connected ({len(active_connections)} total)")

    try:
        # Keep connection alive
        async for msg in ws:
            pass
    except Exception as e:
        print(f"HUD error: {e}")
    finally:
        active_connections.discard(ws)
        print(f"✗ HUD client disconnected ({len(active_connections)} remaining)")

    return ws


async def broadcast_metrics():
    """Broadcast HUD updates to all connected clients"""
    pace = 100
    tension = 0.3

    cue_matrix = {
        # (pace_category, tension_category): cues
        ("slow", "low"): ["Increase pace slightly.", "Speed up a bit.", "Pick up the tempo."],
        ("slow", "ok"): ["Good calm tone. Increase pace.", "Steady composure. Speed up slightly."],
        ("slow", "high"): ["Breathe. Then increase pace.", "Relax first, then speed up."],
        ("ok", "low"): ["Add a bit more energy.", "Great pace. Boost energy slightly."],
        ("ok", "ok"): ["Great composure—keep this rhythm.", "Perfect balance. Maintain this.", "Excellent pace and tone."],
        ("ok", "high"): ["Breathe, slow cadence.", "Good pace. Calm your tone."],
        ("fast", "low"): ["Slow down slightly.", "Reduce pace a bit."],
        ("fast", "ok"): ["Good energy. Slow down slightly.", "Great tone. Reduce pace."],
        ("fast", "high"): ["Pause two seconds; breathe.", "Stop. Take a deep breath.", "Slow down and breathe deeply."]
    }

    while True:
        await asyncio.sleep(2)  # Update every 2 seconds

        if not active_connections:
            continue

        # Simulate realistic metrics
        # Pace varies between 100-160 WPM
        pace += random.uniform(-5, 10)
        pace = max(90, min(pace, 170))

        # Tension varies between 0.2-0.8
        tension += random.uniform(-0.05, 0.1)
        tension = max(0.2, min(tension, 0.85))

        # Select appropriate cue based on pace and tension
        pace_cat = "slow" if pace < 105 else ("fast" if pace > 155 else "ok")
        tension_cat = "low" if tension < 0.30 else ("high" if tension > 0.65 else "ok")

        cues = cue_matrix.get((pace_cat, tension_cat), ["Keep going."])
        cue = random.choice(cues)

        # Build HUD update
        hud_data = {
            "pace_wpm": round(pace, 1),
            "tension": round(tension, 2),
            "cue": cue,
            "pause_ratio": round(random.uniform(0.1, 0.4), 2),
            "trigger_rate_per_min": round(random.uniform(0, 8), 1),
            "loudness_var": round(random.uniform(0.2, 0.6), 2),
            "pitch_instability": round(random.uniform(0.1, 0.4), 2)
        }

        # Broadcast to all connections
        message = json.dumps(hud_data)
        disconnected = set()

        for ws in active_connections:
            try:
                await ws.send_str(message)
            except Exception:
                disconnected.add(ws)

        active_connections.difference_update(disconnected)

        print(f"[{datetime.now().strftime('%H:%M:%S')}] Sent: Pace={pace:.0f} Tension={tension:.2f} Cue=\"{cue}\"")


async def handle_start_session(request):
    """Start a coaching session"""
    session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    return web.json_response({
        "session_id": session_id,
        "status": "active"
    })


async def handle_root(request):
    """Root endpoint"""
    return web.json_response({
        "service": "Recurte NeuroLens Gateway (Simplified)",
        "version": "1.0.0-demo",
        "active_connections": len(active_connections),
        "status": "running"
    })


async def init_app():
    """Initialize web application"""
    app = web.Application()

    # Routes
    app.router.add_get('/', handle_root)
    app.router.add_post('/start_session', handle_start_session)
    app.router.add_get('/ws/audio', websocket_audio)
    app.router.add_get('/ws/hud', websocket_hud)

    # Start background broadcaster
    asyncio.create_task(broadcast_metrics())

    return app


async def main():
    """Main entry point"""
    app = await init_app()

    # Create SSL context for WSS (secure WebSocket)
    ssl_context = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
    ssl_context.load_cert_chain('/tmp/cert.pem', '/tmp/key.pem')

    runner = web.AppRunner(app)
    await runner.setup()

    # Start HTTPS server
    site = web.TCPSite(runner, '0.0.0.0', 8443, ssl_context=ssl_context)
    await site.start()

    print("=" * 60)
    print("✅ BACKEND STARTED!")
    print("=" * 60)
    print()
    print("Gateway running on: https://10.0.0.195:8443")
    print("WebSocket Audio:    wss://10.0.0.195:8443/ws/audio")
    print("WebSocket HUD:      wss://10.0.0.195:8443/ws/hud")
    print()
    print("=" * 60)
    print("Waiting for Quest 3 to connect...")
    print("=" * 60)

    # Keep running
    await asyncio.Event().wait()


if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\n✓ Backend stopped")
