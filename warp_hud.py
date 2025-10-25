#!/usr/bin/env python3
"""
Warp Terminal HUD - Mirrors Quest 3 HUD data
Uses Rich library for beautiful terminal rendering
Optional laptop camera preview for judges
"""
import asyncio
import json
import os
import sys
import argparse
from datetime import datetime
from typing import Optional

import websockets
from rich.console import Console
from rich.live import Live
from rich.layout import Layout
from rich.panel import Panel
from rich.progress import BarColumn, Progress, TextColumn
from rich.table import Table
from rich.text import Text

# Optional camera preview
try:
    import cv2
    CAMERA_AVAILABLE = True
except ImportError:
    CAMERA_AVAILABLE = False

# Configuration
GATEWAY_WS_URL = "ws://localhost:8000/ws/hud"

# State
current_pace = 0.0
current_tension = 0.0
current_cue = "Waiting for session..."
last_update = None
tension_history = []  # Rolling sparkline


class WarpHUD:
    """Warp terminal HUD renderer"""

    def __init__(self, enable_camera: bool = False, camera_index: int = 0):
        self.console = Console()
        self.enable_camera = enable_camera and CAMERA_AVAILABLE
        self.camera = None

        if self.enable_camera:
            try:
                self.camera = cv2.VideoCapture(camera_index)
                if not self.camera.isOpened():
                    self.console.print("[yellow]⚠ Camera not available[/yellow]")
                    self.camera = None
            except Exception as e:
                self.console.print(f"[yellow]⚠ Camera error: {e}[/yellow]")

    def create_layout(self) -> Layout:
        """Create Rich layout"""
        layout = Layout()

        layout.split_column(
            Layout(name="header", size=3),
            Layout(name="main"),
            Layout(name="footer", size=3)
        )

        layout["main"].split_row(
            Layout(name="metrics", ratio=2),
            Layout(name="sparkline", ratio=1)
        )

        return layout

    def render_header(self) -> Panel:
        """Render header panel"""
        header_text = Text()
        header_text.append("Recurte NeuroLens", style="bold cyan")
        header_text.append(" • ", style="white")
        header_text.append("Warp Terminal HUD", style="bold white")

        if last_update:
            age = (datetime.now() - last_update).total_seconds()
            if age < 5:
                status = Text("● LIVE", style="bold green")
            else:
                status = Text("● DELAYED", style="bold yellow")

            header_text.append("  ", style="white")
            header_text.append(status)

        return Panel(header_text, style="cyan")

    def render_metrics(self) -> Panel:
        """Render Pace and Tension metrics"""
        table = Table(show_header=False, box=None, padding=(0, 2))
        table.add_column("Metric", style="bold white", width=12)
        table.add_column("Bar", ratio=1)
        table.add_column("Value", style="bold", width=12)

        # Pace bar
        pace_color = self.get_pace_color(current_pace)
        pace_ratio = min(current_pace / 200, 1.0)

        pace_progress = Progress(
            TextColumn(""),
            BarColumn(bar_width=None),
            TextColumn("{task.percentage:.0f}%"),
            expand=True
        )
        pace_task = pace_progress.add_task("", total=200, completed=current_pace)

        table.add_row(
            "Pace",
            pace_progress,
            f"[{pace_color}]{current_pace:.0f} WPM[/{pace_color}]"
        )

        # Tension bar
        tension_color = self.get_tension_color(current_tension)
        tension_percent = current_tension * 100

        tension_progress = Progress(
            TextColumn(""),
            BarColumn(bar_width=None),
            TextColumn("{task.percentage:.0f}%"),
            expand=True
        )
        tension_task = tension_progress.add_task("", total=100, completed=tension_percent)

        table.add_row(
            "Tension",
            tension_progress,
            f"[{tension_color}]{tension_percent:.0f}%[/{tension_color}]"
        )

        # Coaching cue
        cue_text = Text(current_cue, style="bold yellow", justify="center")

        cue_panel = Panel(
            cue_text,
            title="[bold white]Coaching Cue[/bold white]",
            border_style="yellow",
            padding=(1, 2)
        )

        # Combine
        content = Table(show_header=False, box=None)
        content.add_row(table)
        content.add_row("")
        content.add_row(cue_panel)

        return Panel(content, title="[bold]Metrics[/bold]", border_style="blue")

    def render_sparkline(self) -> Panel:
        """Render tension sparkline (ASCII art)"""
        if not tension_history:
            return Panel(
                Text("No data yet", style="dim", justify="center"),
                title="[bold]60s Recovery[/bold]",
                border_style="green"
            )

        # Create ASCII sparkline
        height = 15
        width = len(tension_history)

        # Normalize to height
        sparkline_chars = "▁▂▃▄▅▆▇█"
        bars = []

        for tension in tension_history:
            index = min(int(tension * len(sparkline_chars)), len(sparkline_chars) - 1)
            bars.append(sparkline_chars[index])

        # Color based on value
        colored_bars = []
        for i, (bar, tension) in enumerate(zip(bars, tension_history)):
            color = self.get_tension_color(tension)
            colored_bars.append(f"[{color}]{bar}[/{color}]")

        sparkline_text = Text.from_markup("".join(colored_bars))

        # Stats
        if tension_history:
            avg_tension = sum(tension_history) / len(tension_history)
            peak_tension = max(tension_history)

            stats = Table(show_header=False, box=None, padding=(0, 1))
            stats.add_column("Label", style="dim")
            stats.add_column("Value", style="bold")

            stats.add_row("Avg", f"{avg_tension * 100:.0f}%")
            stats.add_row("Peak", f"{peak_tension * 100:.0f}%")

            content = Table(show_header=False, box=None)
            content.add_row(sparkline_text)
            content.add_row("")
            content.add_row(stats)
        else:
            content = sparkline_text

        return Panel(content, title="[bold]60s Recovery[/bold]", border_style="green")

    def render_footer(self) -> Panel:
        """Render footer with status info"""
        footer_text = Text()

        if last_update:
            timestamp = last_update.strftime("%H:%M:%S")
            footer_text.append(f"Last update: {timestamp}", style="dim")
        else:
            footer_text.append("Waiting for data...", style="dim yellow")

        footer_text.append("  •  ", style="dim")
        footer_text.append("Press Ctrl+C to exit", style="dim")

        if self.camera:
            footer_text.append("  •  ", style="dim")
            footer_text.append("📷 Camera active", style="dim green")

        return Panel(footer_text, style="dim")

    def get_pace_color(self, pace: float) -> str:
        """Get color for pace value"""
        if pace < 105:
            return "red"
        elif pace > 155:
            return "yellow"
        else:
            return "green"

    def get_tension_color(self, tension: float) -> str:
        """Get color for tension value"""
        if tension < 0.30:
            return "cyan"
        elif tension > 0.65:
            return "red"
        else:
            return "green"

    def render(self) -> Layout:
        """Render complete HUD"""
        layout = self.create_layout()

        layout["header"].update(self.render_header())
        layout["metrics"].update(self.render_metrics())
        layout["sparkline"].update(self.render_sparkline())
        layout["footer"].update(self.render_footer())

        return layout

    def show_camera_preview(self):
        """Show camera preview in separate window (for judges)"""
        if not self.camera:
            return

        try:
            ret, frame = self.camera.read()
            if ret:
                # Resize for preview
                small_frame = cv2.resize(frame, (320, 240))

                # Add overlay
                cv2.putText(
                    small_frame,
                    "Judge Preview Only",
                    (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    (0, 255, 0),
                    1
                )

                cv2.imshow("Presenter View", small_frame)
                cv2.waitKey(1)

        except Exception as e:
            pass  # Ignore camera errors

    def cleanup(self):
        """Cleanup resources"""
        if self.camera:
            self.camera.release()
            cv2.destroyAllWindows()


async def hud_receiver(hud: WarpHUD):
    """Receive HUD updates from gateway"""
    global current_pace, current_tension, current_cue, last_update, tension_history

    while True:
        try:
            async with websockets.connect(GATEWAY_WS_URL) as websocket:
                hud.console.print("[green]✓ Connected to gateway[/green]")

                async for message in websocket:
                    data = json.loads(message)

                    # Update state
                    current_pace = data.get("pace_wpm", 0)
                    current_tension = data.get("tension", 0)

                    if "cue" in data:
                        current_cue = data["cue"]

                    last_update = datetime.now()

                    # Update tension history (keep 60 points)
                    tension_history.append(current_tension)
                    if len(tension_history) > 60:
                        tension_history.pop(0)

        except websockets.exceptions.ConnectionClosed:
            hud.console.print("[yellow]⚠ Connection lost. Reconnecting...[/yellow]")
            await asyncio.sleep(2)

        except Exception as e:
            hud.console.print(f"[red]✗ Error: {e}[/red]")
            await asyncio.sleep(2)


async def main(enable_camera: bool = False, camera_index: int = 0):
    """Main HUD loop"""
    hud = WarpHUD(enable_camera=enable_camera, camera_index=camera_index)

    try:
        # Start WebSocket receiver
        receiver_task = asyncio.create_task(hud_receiver(hud))

        # Live display
        with Live(hud.render(), refresh_per_second=4, console=hud.console) as live:
            while True:
                live.update(hud.render())

                # Optional camera preview
                if hud.camera:
                    hud.show_camera_preview()

                await asyncio.sleep(0.25)

    except KeyboardInterrupt:
        hud.console.print("\n[yellow]Shutting down...[/yellow]")

    finally:
        hud.cleanup()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Recurte NeuroLens Warp HUD")
    parser.add_argument(
        "--camera",
        action="store_true",
        help="Enable laptop camera preview (for judges)"
    )
    parser.add_argument(
        "--camera-index",
        type=int,
        default=0,
        help="Camera device index (default: 0)"
    )

    args = parser.parse_args()

    # Check camera dependencies
    if args.camera and not CAMERA_AVAILABLE:
        print("⚠ Camera preview requires opencv-python")
        print("  Install: pip install opencv-python")
        sys.exit(1)

    # Run HUD
    try:
        asyncio.run(main(
            enable_camera=args.camera,
            camera_index=args.camera_index
        ))
    except KeyboardInterrupt:
        print("\nExited.")
