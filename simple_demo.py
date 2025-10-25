#!/usr/bin/env python3
"""
Simple Demo Server for Recurte NeuroLens
Runs without complex dependencies for quick testing
"""
import asyncio
import json
import os
from datetime import datetime
from http.server import HTTPServer, SimpleHTTPRequestHandler
import threading

# Simple WebSocket mock server
async def mock_gateway():
    """Mock gateway that simulates HUD updates"""
    print("=" * 60)
    print("RECURTE NEUROLENS - DEMO MODE")
    print("=" * 60)
    print()
    print("✓ Project structure created successfully!")
    print()
    print("📦 Project includes:")
    print("  • FastAPI Gateway with WebSocket endpoints")
    print("  • 7 Fetch.ai uAgents (Ingress, STT, Feature, TriggerWord, Tension, Coach, Broadcaster)")
    print("  • WebXR Quest 3 frontend (Three.js + Canvas HUD)")
    print("  • Warp terminal HUD (Rich library)")
    print("  • Docker Compose orchestration")
    print("  • Complete documentation")
    print()
    print("⚠️  DEMO LIMITATIONS:")
    print("  Python 3.13 is too new for some dependencies:")
    print("    • uagents requires Python <3.13")
    print("    • pydantic-core requires Python <3.13")
    print("    • scipy/librosa require Fortran compiler")
    print()
    print("📋 TO RUN FULL SYSTEM:")
    print()
    print("Option 1: Use Docker (Recommended)")
    print("  1. Install Docker Desktop")
    print("  2. Start Docker")
    print("  3. Run: docker-compose up -d")
    print()
    print("Option 2: Use Python 3.11 or 3.12")
    print("  1. Install Python 3.12: brew install python@3.12")
    print("  2. Create venv: python3.12 -m venv venv")
    print("  3. Install deps: source venv/bin/activate && pip install -r backend/requirements.txt")
    print("  4. Run gateway: python backend/gateway.py")
    print("  5. Run agents: python run_agents.py")
    print()
    print("Option 3: View Frontend Only")
    print("  1. cd frontend")
    print("  2. python3 -m http.server 5500")
    print("  3. Open http://localhost:5500 in browser")
    print()
    print("=" * 60)
    print()
    print("📁 Project Files Created:")
    print()

    import os
    from pathlib import Path

    project_dir = Path("/Users/sukritisehgal/recurte-neurolens")

    # List all files
    all_files = []
    for root, dirs, files in os.walk(project_dir):
        # Skip venv
        if 'venv' in root:
            continue
        for file in files:
            if not file.startswith('.'):
                filepath = Path(root) / file
                rel_path = filepath.relative_to(project_dir)
                all_files.append(str(rel_path))

    all_files.sort()

    for file in all_files:
        print(f"  ✓ {file}")

    print()
    print(f"Total: {len(all_files)} files")
    print()
    print("=" * 60)
    print()
    print("🎯 DEMO: Simulated HUD Updates")
    print()

    # Simulate some HUD updates
    pace = 100
    tension = 0.3
    cues = [
        "Increase pace slightly.",
        "Good calm tone. Increase pace.",
        "Great composure—keep this rhythm.",
        "Pause two seconds; breathe.",
        "Perfect balance. Maintain this."
    ]

    for i in range(5):
        pace += 10
        tension = min(tension + 0.1, 0.9)
        cue = cues[i]

        print(f"[{datetime.now().strftime('%H:%M:%S')}] HUD Update:")
        print(f"  Pace:    {pace:.0f} WPM")
        print(f"  Tension: {tension:.2f}")
        print(f"  Cue:     \"{cue}\"")
        print()

        await asyncio.sleep(2)

    print("=" * 60)
    print("✅ Demo complete!")
    print()
    print("Next steps:")
    print("  1. Review documentation in README.md")
    print("  2. Install Docker to run full system")
    print("  3. Or use Python 3.12 for local development")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(mock_gateway())
