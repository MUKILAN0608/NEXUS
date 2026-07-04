import io
import json
import sqlite3
from dataclasses import dataclass
from typing import List

import torch
from torch_geometric.data import InMemoryDataset, Data
from utils.logger import get_logger


@dataclass
class TemporalSample:
    history: List[Data]
    target: Data


class TemporalGraphDataset(InMemoryDataset):
    def __init__(self, db_path: str, sequence_length: int = 4, transform=None, pre_transform=None):
        self.db_path = db_path
        self.sequence_length = sequence_length
        super().__init__(None, transform, pre_transform)
        self.log = get_logger(self.__class__.__name__)
        self.data, self.slices = self.load()

    @property
    def raw_file_names(self):
        return []

    @property
    def processed_file_names(self):
        return []

    def download(self):
        pass

    def process(self):
        pass

    def load(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT
                sequence_id,
                start_timestamp,
                end_timestamp,
                target_timestamp,
                memory_pressure,
                fragmentation,
                swap_usage,
                huge_page_usage,
                numa_imbalance
            FROM temporal_sequences
            ORDER BY sequence_id ASC
            """
        ).fetchall()
        if not rows:
            rows = self._build_sequence_rows_from_snapshots(conn)

        graph_rows = conn.execute("SELECT timestamp, data FROM graph_snapshots").fetchall()
        graph_blobs = {row["timestamp"]: row["data"] for row in graph_rows}
        conn.close()

        dataset: List[Data] = []
        for row in rows:
            timestamps = self._history_timestamps(conn=None, row=row, graph_blobs=graph_blobs)
            if len(timestamps) != self.sequence_length:
                continue
            history = []
            for timestamp in timestamps:
                blob = graph_blobs.get(timestamp)
                if blob is None:
                    history = []
                    break
                try:
                    history.append(torch.load(io.BytesIO(blob), weights_only=False))
                except Exception as exc:
                    self.log.warning("Failed to load graph snapshot %s: %s", timestamp, exc)
                    history = []
                    break
            if not history:
                continue
            dataset.append(self._build_sequence(history, row))

        if not dataset:
            self.log.warning("No temporal samples found in database")
            return [], {}
        data, slices = self.collate(dataset)
        return data, slices

    def _build_sequence_rows_from_snapshots(self, conn: sqlite3.Connection) -> List[sqlite3.Row]:
        timestamps = [
            row["timestamp"]
            for row in conn.execute("SELECT timestamp FROM graph_snapshots ORDER BY timestamp ASC").fetchall()
        ]
        if len(timestamps) <= self.sequence_length:
            return []

        rows = []
        for idx in range(len(timestamps) - self.sequence_length):
            end_ts = timestamps[idx + self.sequence_length - 1]
            target_ts = timestamps[idx + self.sequence_length]
            metrics = dict(
                conn.execute("SELECT * FROM memory_metrics WHERE timestamp = ?", (target_ts,)).fetchone() or {}
            )
            total_ram = metrics.get("total_ram") or 1
            swap_total = metrics.get("swap_total") or 0
            huge_total = metrics.get("huge_pages_total") or 0
            row = {
                "sequence_id": idx,
                "start_timestamp": timestamps[idx],
                "end_timestamp": end_ts,
                "target_timestamp": target_ts,
                "memory_pressure": (total_ram - (metrics.get("available_ram") or metrics.get("free_ram") or 0)) / total_ram,
                "fragmentation": self._compute_fragmentation(metrics),
                "swap_usage": ((swap_total - (metrics.get("swap_free") or 0)) / swap_total) if swap_total > 0 else 0.0,
                "huge_page_usage": ((huge_total - (metrics.get("huge_pages_free") or 0)) / huge_total) if huge_total > 0 else 0.0,
                "numa_imbalance": self._compute_numa_imbalance(metrics),
            }
            rows.append(row)
        return rows

    def _decode_json_metric(self, value):
        if not value:
            return {}
        if isinstance(value, dict):
            return value
        try:
            return json.loads(value)
        except (TypeError, json.JSONDecodeError):
            return {}

    def _compute_fragmentation(self, metrics) -> float:
        buddy = self._decode_json_metric(metrics.get("buddy_stats"))
        if not buddy:
            return 0.0
        total_free_blocks = 0.0
        largest_zone_blocks = 0.0
        for value in buddy.values():
            if isinstance(value, dict):
                counts = [float(item) for item in value.values() if isinstance(item, (int, float))]
            elif isinstance(value, list):
                counts = [float(item) for item in value if isinstance(item, (int, float))]
            elif isinstance(value, (int, float)):
                counts = [float(value)]
            else:
                counts = []
            total_free_blocks += sum(counts)
            largest_zone_blocks += max(counts) if counts else 0.0
        if total_free_blocks <= 0:
            return 0.0
        return max(0.0, min(1.0, 1.0 - (largest_zone_blocks / total_free_blocks)))

    def _compute_numa_imbalance(self, metrics) -> float:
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

    def _history_timestamps(self, conn, row, graph_blobs) -> List[int]:
        ordered = sorted(ts for ts in graph_blobs if row["start_timestamp"] <= ts <= row["end_timestamp"])
        return ordered[: self.sequence_length]

    def _build_sequence(self, history: List[Data], row) -> Data:
        x_parts = []
        edge_parts = []
        edge_attr_parts = []
        offset = 0
        for snapshot in history:
            x_parts.append(snapshot.x)
            if snapshot.edge_index.numel() > 0:
                edge_parts.append(snapshot.edge_index + offset)
            if getattr(snapshot, "edge_attr", None) is not None:
                edge_attr_parts.append(snapshot.edge_attr)
            offset += snapshot.num_nodes

        x = torch.cat(x_parts, dim=0)
        edge_index = torch.cat(edge_parts, dim=1) if edge_parts else torch.empty((2, 0), dtype=torch.long)
        if edge_attr_parts:
            edge_attr = torch.cat(edge_attr_parts, dim=0)
        else:
            edge_attr = torch.empty((0,), dtype=torch.long)
        batch = torch.zeros(x.size(0), dtype=torch.long)
        target = torch.tensor(
            [[
                float(row["memory_pressure"] or 0.0),
                float(row["fragmentation"] or 0.0),
                float(row["swap_usage"] or 0.0),
                float(row["huge_page_usage"] or 0.0),
                float(row["numa_imbalance"] or 0.0),
            ]],
            dtype=torch.float32,
        )
        data = Data(
            x=x,
            edge_index=edge_index,
            edge_attr=edge_attr,
            batch=batch,
            target=target,
        )
        return data
