#!/usr/bin/env python3
"""
Agent Runner - Start all uAgents locally for development
Alternative to Docker for easier debugging
"""
import asyncio
import multiprocessing
import sys
import os
import signal
from pathlib import Path

# Add backend to path
backend_dir = Path(__file__).parent / "backend"
sys.path.insert(0, str(backend_dir))

# Import agents
from agents.ingress_agent import ingress_agent
from agents.stt_agent import stt_agent
from agents.feature_agent import feature_agent
from agents.trigger_agent import trigger_agent
from agents.tension_agent import tension_agent
from agents.coach_agent import coach_agent
from agents.broadcaster_agent import broadcaster_agent


def run_agent(agent, name):
    """Run a single agent in a process"""
    try:
        print(f"✓ Starting {name}...")
        agent.run()
    except KeyboardInterrupt:
        print(f"✗ Stopping {name}...")
    except Exception as e:
        print(f"✗ {name} error: {e}")


def main():
    """Start all agents in parallel"""
    print("🚀 Starting all uAgents...")
    print("Press Ctrl+C to stop all agents\n")

    # Check environment
    if not os.getenv("DEEPGRAM_API_KEY"):
        print("⚠️  Warning: DEEPGRAM_API_KEY not set")
        print("STT Agent may fail without API key\n")

    # Define agents
    agents = [
        (ingress_agent, "Ingress Agent"),
        (stt_agent, "STT Agent"),
        (feature_agent, "Feature Agent"),
        (trigger_agent, "TriggerWord Agent"),
        (tension_agent, "Tension Agent"),
        (coach_agent, "Coach Agent"),
        (broadcaster_agent, "Broadcaster Agent"),
    ]

    # Start each agent in a separate process
    processes = []

    for agent, name in agents:
        process = multiprocessing.Process(target=run_agent, args=(agent, name))
        process.start()
        processes.append((process, name))

    print("\n✅ All agents started!\n")
    print("Agent status:")
    for i, (agent, name) in enumerate(agents, 1):
        print(f"  {i}. {name} - http://localhost:{8000+i}")

    print("\nLogs will appear below:")
    print("-" * 60)

    # Wait for Ctrl+C
    try:
        # Keep main process alive
        for process, _ in processes:
            process.join()

    except KeyboardInterrupt:
        print("\n\n🛑 Stopping all agents...")

        # Terminate all processes
        for process, name in processes:
            print(f"   Stopping {name}...")
            process.terminate()

        # Wait for cleanup
        for process, _ in processes:
            process.join(timeout=2)

        print("✅ All agents stopped")


if __name__ == "__main__":
    # Handle signals
    signal.signal(signal.SIGINT, lambda s, f: sys.exit(0))
    signal.signal(signal.SIGTERM, lambda s, f: sys.exit(0))

    main()
