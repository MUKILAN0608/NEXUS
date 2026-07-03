"""Temporal graph sequence generator from collected snapshots."""
import io
import sqlite3
from typing import Dict

import torch
from database.access import DatabaseClient
from utils.logger import get_logger


class TemporalSequenceGenerator:
    """Generates temporal graph sequences for training."""

    def __init__(self, config: Dict):
        self.log = get_logger(self.__class__.__name__)
        self.db = DatabaseClient(config["dataset"]["sqlite_path"])
        self.seq_length = config["dataset"]["sequence_length"]
        self.predict_horizon = config["dataset"]["predict_horizon"]

    def _load_graph_snapshot(self, timestamp: int) -> torch.Tensor:
        """Load a graph snapshot from database."""
        cursor = self.db.conn.execute(
            "SELECT data FROM graph_snapshots WHERE timestamp = ?",
            (timestamp,)
        )
        row = cursor.fetchone()
        if row is None:
            return None
        try:
            return torch.load(io.BytesIO(row[0]), weights_only=False)
        except Exception as exc:
            self.log.warning("Failed to load graph snapshot %s: %s", timestamp, exc)
            return None

    def _compute_labels(self, current_ts: int, future_ts: int) -> Dict[str, float]:
        """Compute target labels from memory metrics."""
        cursor = self.db.conn.execute(
            "SELECT * FROM memory_metrics WHERE timestamp = ?",
            (future_ts,)
        )
        future = dict(cursor.fetchone() or {})
        
        total_ram = future.get("total_ram") or 1
        free_ram = future.get("free_ram") or 0
        available_ram = future.get("available_ram")
        swap_total = future.get("swap_total") or 0
        swap_free = future.get("swap_free") or 0
        huge_pages_total = future.get("huge_pages_total") or 0
        huge_pages_free = future.get("huge_pages_free") or 0
        huge_pages_used = future.get("huge_pages_used")
        if huge_pages_used is None:
            huge_pages_used = max(huge_pages_total - huge_pages_free, 0)
        
        labels = {
            "memory_pressure": float((total_ram - (available_ram if available_ram is not None else free_ram)) / total_ram) if total_ram > 0 else 0.0,
            "fragmentation": 0.5,  # Placeholder
            "swap_usage": float(swap_total - swap_free) / swap_total if swap_total > 0 else 0.0,
            "huge_page_usage": float(huge_pages_used / huge_pages_total) if huge_pages_total > 0 else 0.0,
            "numa_imbalance": 0.3,  # Placeholder
        }
        return labels

    def generate_sequences(self, min_snapshot_count: int = None) -> int:
        """Generate temporal sequences from graph snapshots."""
        if min_snapshot_count is None:
            min_snapshot_count = self.seq_length + self.predict_horizon + 10
        
        # Query all graph snapshot timestamps
        cursor = self.db.conn.execute(
            "SELECT timestamp FROM graph_snapshots ORDER BY timestamp ASC"
        )
        timestamps = [row[0] for row in cursor.fetchall()]
        
        if len(timestamps) < min_snapshot_count:
            self.log.warning("Insufficient snapshots: %d < %d", len(timestamps), min_snapshot_count)
            return 0
        
        self.log.info("Generating sequences from %d snapshots", len(timestamps))
        
        seq_id = 0
        sequences_created = 0
        cursor = self.db.conn.execute("SELECT COALESCE(MAX(sequence_id), -1) + 1 FROM temporal_sequences")
        seq_id = int(cursor.fetchone()[0])
        
        for idx in range(len(timestamps) - self.seq_length - self.predict_horizon + 1):
            start_ts = timestamps[idx]
            end_ts = timestamps[idx + self.seq_length - 1]
            target_ts = timestamps[idx + self.seq_length + self.predict_horizon - 1]
            
            # Verify all graphs exist
            history_graphs = []
            valid = True
            for i in range(self.seq_length):
                graph = self._load_graph_snapshot(timestamps[idx + i])
                if graph is None:
                    valid = False
                    break
                history_graphs.append(graph)
            
            if not valid:
                continue
            
            target_graph = self._load_graph_snapshot(target_ts)
            if target_graph is None:
                continue
            
            # Compute labels
            labels = self._compute_labels(end_ts, target_ts)
            
            # Insert into database
            try:
                exists = self.db.conn.execute(
                    "SELECT 1 FROM temporal_sequences WHERE start_timestamp = ? AND target_timestamp = ?",
                    (start_ts, target_ts),
                ).fetchone()
                if exists:
                    continue
                self.db.insert_temporal_sequence(
                    seq_id=seq_id,
                    start_ts=start_ts,
                    end_ts=end_ts,
                    target_ts=target_ts,
                    hist_len=self.seq_length,
                    graph_count=len(history_graphs),
                    labels=labels
                )
                sequences_created += 1
                seq_id += 1
            except sqlite3.IntegrityError:
                continue
        
        self.log.info("Created %d temporal sequences", sequences_created)
        self.db.set_metadata("last_sequence_generation", str(seq_id))
        return sequences_created

    def run(self) -> None:
        """Continuously generate sequences as data arrives."""
        self.log.info("Temporal sequence generator started")
        import time
        while True:
            try:
                count = self.generate_sequences()
                if count > 0:
                    self.log.info("Generated %d new sequences", count)
            except Exception as exc:
                self.log.exception("Sequence generation error: %s", exc)
            time.sleep(10)
