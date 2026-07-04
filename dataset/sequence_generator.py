"""Temporal graph sequence generator from collected snapshots."""
import io
import json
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

    def _decode_json_metric(self, value):
        if not value:
            return {}
        if isinstance(value, dict):
            return value
        try:
            return json.loads(value)
        except (TypeError, json.JSONDecodeError):
            return {}

    def _compute_fragmentation(self, metrics: Dict) -> float:
        buddy = self._decode_json_metric(metrics.get("buddy_stats"))
        if not buddy:
            return 0.0
        total_free_blocks = 0.0
        largest_zone_blocks = 0.0
        for value in buddy.values():
            if isinstance(value, dict):
                counts = [float(item) for item in value.values() if isinstance(item, (int, float))]
                zone_total = sum(counts)
                zone_largest = max(counts) if counts else 0.0
            elif isinstance(value, list):
                counts = [float(item) for item in value if isinstance(item, (int, float))]
                zone_total = sum(counts)
                zone_largest = max(counts) if counts else 0.0
            elif isinstance(value, (int, float)):
                zone_total = float(value)
                zone_largest = float(value)
            else:
                continue
            total_free_blocks += zone_total
            largest_zone_blocks += zone_largest
        if total_free_blocks <= 0:
            return 0.0
        return max(0.0, min(1.0, 1.0 - (largest_zone_blocks / total_free_blocks)))

    def _compute_numa_imbalance(self, metrics: Dict) -> float:
        numa = self._decode_json_metric(metrics.get("numa_stats"))
        numeric_values = []
        for value in numa.values():
            if isinstance(value, (int, float)):
                numeric_values.append(float(value))
            elif isinstance(value, str):
                for token in value.replace(":", " ").split():
                    if token.isdigit():
                        numeric_values.append(float(token))
        if len(numeric_values) < 2:
            return 0.0
        total = sum(numeric_values)
        if total <= 0:
            return 0.0
        return max(0.0, min(1.0, (max(numeric_values) - min(numeric_values)) / total))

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
            "fragmentation": self._compute_fragmentation(future),
            "swap_usage": float(swap_total - swap_free) / swap_total if swap_total > 0 else 0.0,
            "huge_page_usage": float(huge_pages_used / huge_pages_total) if huge_pages_total > 0 else 0.0,
            "numa_imbalance": self._compute_numa_imbalance(future),
        }
        return labels

    def generate_sequences(self, min_snapshot_count: int = None, refresh_existing: bool = False) -> int:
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
        sequences_updated = 0
        cursor = self.db.conn.execute("SELECT COALESCE(MAX(sequence_id), -1) + 1 FROM temporal_sequences")
        seq_id = int(cursor.fetchone()[0])
        
        for idx in range(len(timestamps) - self.seq_length - self.predict_horizon + 1):
            start_ts = timestamps[idx]
            end_ts = timestamps[idx + self.seq_length - 1]
            target_ts = timestamps[idx + self.seq_length + self.predict_horizon - 1]

            if not refresh_existing:
                exists = self.db.conn.execute(
                    "SELECT 1 FROM temporal_sequences WHERE start_timestamp = ? AND target_timestamp = ?",
                    (start_ts, target_ts),
                ).fetchone()
                if exists:
                    continue
            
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
                    if not refresh_existing:
                        continue
                    self.db.conn.execute(
                        """
                        UPDATE temporal_sequences
                        SET
                            end_timestamp = ?,
                            history_length = ?,
                            graph_count = ?,
                            memory_pressure = ?,
                            fragmentation = ?,
                            swap_usage = ?,
                            huge_page_usage = ?,
                            numa_imbalance = ?
                        WHERE start_timestamp = ? AND target_timestamp = ?
                        """,
                        (
                            end_ts,
                            self.seq_length,
                            len(history_graphs),
                            labels["memory_pressure"],
                            labels["fragmentation"],
                            labels["swap_usage"],
                            labels["huge_page_usage"],
                            labels["numa_imbalance"],
                            start_ts,
                            target_ts,
                        ),
                    )
                    sequences_updated += 1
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
        
        self.db.conn.commit()
        self.log.info("Created %d temporal sequences; refreshed %d existing sequences", sequences_created, sequences_updated)
        self.db.set_metadata("last_sequence_generation", str(seq_id))
        return sequences_created + sequences_updated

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
