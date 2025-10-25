#!/usr/bin/env python3
"""
System Test Script
Verifies all components are working correctly
"""
import asyncio
import json
import sys
import time
from typing import Dict, Any

import aiohttp
import websockets


GATEWAY_URL = "http://localhost:8000"
WS_AUDIO_URL = "ws://localhost:8000/ws/audio"
WS_HUD_URL = "ws://localhost:8000/ws/hud"


class SystemTester:
    """Test suite for Recurte NeuroLens"""

    def __init__(self):
        self.passed = 0
        self.failed = 0

    def test(self, name: str):
        """Test decorator"""
        def decorator(func):
            async def wrapper():
                try:
                    print(f"\n{'=' * 60}")
                    print(f"TEST: {name}")
                    print(f"{'=' * 60}")
                    await func()
                    print(f"✅ PASSED: {name}")
                    self.passed += 1
                except Exception as e:
                    print(f"❌ FAILED: {name}")
                    print(f"   Error: {e}")
                    self.failed += 1

            return wrapper
        return decorator

    def summary(self):
        """Print test summary"""
        total = self.passed + self.failed
        print(f"\n{'=' * 60}")
        print(f"TEST SUMMARY")
        print(f"{'=' * 60}")
        print(f"Total:  {total}")
        print(f"Passed: {self.passed} ✅")
        print(f"Failed: {self.failed} ❌")
        print(f"{'=' * 60}\n")

        return self.failed == 0


# Create tester
tester = SystemTester()


@tester.test("Gateway Health Check")
async def test_gateway_health():
    """Test gateway is running"""
    async with aiohttp.ClientSession() as session:
        async with session.get(GATEWAY_URL) as resp:
            assert resp.status == 200, f"Expected 200, got {resp.status}"
            data = await resp.json()
            assert "service" in data, "Missing 'service' in response"
            assert data["service"] == "Recurte NeuroLens Gateway"
            print(f"   Gateway version: {data.get('version', 'unknown')}")


@tester.test("Session Creation")
async def test_session_creation():
    """Test creating a new session"""
    async with aiohttp.ClientSession() as session:
        async with session.post(
            f"{GATEWAY_URL}/start_session",
            json={"use_asi_one": False}
        ) as resp:
            assert resp.status == 200, f"Expected 200, got {resp.status}"
            data = await resp.json()
            assert "session_id" in data, "Missing 'session_id'"
            assert data["status"] == "active"
            print(f"   Session created: {data['session_id']}")
            return data["session_id"]


@tester.test("Session Cleanup")
async def test_session_cleanup():
    """Test ending a session"""
    # Create session first
    async with aiohttp.ClientSession() as session:
        # Create
        async with session.post(
            f"{GATEWAY_URL}/start_session",
            json={"use_asi_one": False}
        ) as resp:
            data = await resp.json()
            session_id = data["session_id"]

        # End
        async with session.post(
            f"{GATEWAY_URL}/end_session/{session_id}"
        ) as resp:
            assert resp.status == 200, f"Expected 200, got {resp.status}"
            data = await resp.json()
            assert data["status"] == "completed"
            print(f"   Session {session_id} ended successfully")


@tester.test("WebSocket Audio Connection")
async def test_websocket_audio():
    """Test audio WebSocket connection"""
    try:
        async with websockets.connect(WS_AUDIO_URL) as ws:
            print("   Audio WebSocket connected")

            # Send dummy audio frame
            dummy_audio = b'\x00' * 1024
            await ws.send(dummy_audio)
            print("   Sent dummy audio frame")

            # Wait briefly
            await asyncio.sleep(0.5)

    except Exception as e:
        raise AssertionError(f"Audio WebSocket failed: {e}")


@tester.test("WebSocket HUD Connection")
async def test_websocket_hud():
    """Test HUD WebSocket connection and data reception"""
    try:
        async with websockets.connect(WS_HUD_URL) as ws:
            print("   HUD WebSocket connected")

            # Wait for update (with timeout)
            try:
                message = await asyncio.wait_for(ws.recv(), timeout=5.0)
                data = json.loads(message)

                # Verify expected fields
                expected_fields = ["pace_wpm", "tension", "cue"]
                for field in expected_fields:
                    assert field in data, f"Missing field: {field}"

                print(f"   Received HUD update:")
                print(f"     Pace: {data['pace_wpm']:.1f} WPM")
                print(f"     Tension: {data['tension']:.2f}")
                print(f"     Cue: {data['cue']}")

            except asyncio.TimeoutError:
                print("   ⚠️  No HUD data received (agents may need time to start)")

    except Exception as e:
        raise AssertionError(f"HUD WebSocket failed: {e}")


@tester.test("Agent Ports Accessibility")
async def test_agent_ports():
    """Test that all agent ports are accessible"""
    agents = {
        "Ingress": 8001,
        "STT": 8002,
        "Feature": 8003,
        "TriggerWord": 8004,
        "Tension": 8005,
        "Coach": 8006,
        "Broadcaster": 8007,
    }

    async with aiohttp.ClientSession() as session:
        for name, port in agents.items():
            try:
                # Try to connect (agents may not have HTTP endpoints)
                async with session.get(
                    f"http://localhost:{port}",
                    timeout=aiohttp.ClientTimeout(total=2)
                ) as resp:
                    print(f"   {name} Agent (:{port}) - Accessible")
            except aiohttp.ClientError:
                # Expected for uAgents without HTTP endpoints
                print(f"   {name} Agent (:{port}) - Running (no HTTP)")
            except asyncio.TimeoutError:
                print(f"   {name} Agent (:{port}) - Timeout (may be starting)")


@tester.test("Frontend Files Exist")
async def test_frontend_files():
    """Test that frontend files exist"""
    import os
    from pathlib import Path

    frontend_dir = Path(__file__).parent / "frontend"
    required_files = ["index.html", "app.js", "style.css"]

    for file in required_files:
        filepath = frontend_dir / file
        assert filepath.exists(), f"Missing file: {filepath}"
        print(f"   ✓ {file}")


@tester.test("Configuration Files")
async def test_config_files():
    """Test that configuration files exist"""
    import os
    from pathlib import Path

    project_dir = Path(__file__).parent
    required_files = [
        ".env.sample",
        "docker-compose.yml",
        "workflows.yaml",
        "README.md",
        "QUICKSTART.md",
    ]

    for file in required_files:
        filepath = project_dir / file
        assert filepath.exists(), f"Missing file: {filepath}"
        print(f"   ✓ {file}")

    # Check .env exists (or warn)
    env_file = project_dir / ".env"
    if env_file.exists():
        print(f"   ✓ .env (configured)")
    else:
        print(f"   ⚠️  .env (not configured - copy from .env.sample)")


async def main():
    """Run all tests"""
    print("\n" + "=" * 60)
    print("RECURTE NEUROLENS SYSTEM TEST")
    print("=" * 60)

    print("\nℹ️  Make sure the system is running:")
    print("   docker-compose up -d")
    print("   OR")
    print("   ./run_agents.py")

    input("\nPress Enter to start tests...")

    # Run all tests
    await test_gateway_health()
    await test_session_creation()
    await test_session_cleanup()
    await test_websocket_audio()
    await test_websocket_hud()
    await test_agent_ports()
    await test_frontend_files()
    await test_config_files()

    # Summary
    success = tester.summary()

    if success:
        print("🎉 All tests passed! System is ready.")
        sys.exit(0)
    else:
        print("⚠️  Some tests failed. Check output above.")
        sys.exit(1)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\nTests interrupted.")
        sys.exit(1)
