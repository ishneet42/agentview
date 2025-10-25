"""
Optional Chroma storage for session aggregates only
No per-point timestamps stored
"""
import os
from typing import Dict, Optional

try:
    import chromadb
    from chromadb.config import Settings
    CHROMA_AVAILABLE = True
except ImportError:
    CHROMA_AVAILABLE = False


class StorageManager:
    """
    Manages session aggregate storage using ChromaDB
    Only stores: session_id, avg/peak metrics (no per-point traces)
    """

    def __init__(self, persist_dir: str = "./chroma_data"):
        self.persist_dir = persist_dir
        self.enabled = False

        if not CHROMA_AVAILABLE:
            print(f"⚠ ChromaDB not installed - storage disabled")
            return

        try:
            # Initialize ChromaDB client
            self.client = chromadb.Client(Settings(
                persist_directory=persist_dir,
                anonymized_telemetry=False
            ))

            # Get or create collection for session aggregates
            self.collection = self.client.get_or_create_collection(
                name="session_aggregates",
                metadata={"description": "Session-level metrics aggregates"}
            )

            self.enabled = True
            print(f"✓ Storage initialized: {persist_dir}")

        except Exception as e:
            print(f"⚠ Storage disabled: {e}")
            self.enabled = False

    def save_session_aggregate(self, aggregates: Dict):
        """
        Save session-level aggregates only
        No per-point timestamps
        """
        if not self.enabled:
            return

        try:
            session_id = aggregates["session_id"]

            # Prepare metadata (all scalar values)
            metadata = {
                "started_at": aggregates.get("started_at", ""),
                "ended_at": aggregates.get("ended_at", ""),
                "avg_pace": float(aggregates.get("avg_pace", 0)),
                "peak_pace": float(aggregates.get("peak_pace", 0)),
                "avg_tension": float(aggregates.get("avg_tension", 0)),
                "peak_tension": float(aggregates.get("peak_tension", 0)),
                "top_trigger_rate": float(aggregates.get("top_trigger_rate", 0)),
                "avg_trigger_rate": float(aggregates.get("avg_trigger_rate", 0)),
            }

            # Create summary document
            document = f"""
Session: {session_id}
Duration: {aggregates.get('started_at', '')} to {aggregates.get('ended_at', '')}
Avg Pace: {metadata['avg_pace']:.1f} WPM (peak: {metadata['peak_pace']:.1f})
Avg Tension: {metadata['avg_tension']:.2f} (peak: {metadata['peak_tension']:.2f})
Avg Trigger Rate: {metadata['avg_trigger_rate']:.1f}/min (top: {metadata['top_trigger_rate']:.1f})
            """.strip()

            # Store aggregate
            self.collection.add(
                ids=[session_id],
                documents=[document],
                metadatas=[metadata]
            )

            print(f"✓ Saved aggregates for session {session_id}")

        except Exception as e:
            print(f"✗ Failed to save aggregates: {e}")

    def get_session_aggregate(self, session_id: str) -> Optional[Dict]:
        """Retrieve session aggregate by ID"""
        if not self.enabled:
            return None

        try:
            result = self.collection.get(
                ids=[session_id],
                include=["metadatas", "documents"]
            )

            if result["ids"]:
                return result["metadatas"][0]

            return None

        except Exception as e:
            print(f"✗ Failed to retrieve aggregate: {e}")
            return None

    def query_recent_sessions(self, limit: int = 10):
        """Query recent sessions"""
        if not self.enabled:
            return []

        try:
            result = self.collection.get(
                limit=limit,
                include=["metadatas", "documents"]
            )

            return result["metadatas"]

        except Exception as e:
            print(f"✗ Query failed: {e}")
            return []
