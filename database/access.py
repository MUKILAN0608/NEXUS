import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from database.schema import initialize_database


class DatabaseClient:
    def __init__(self, path: str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        initialize_database(str(self.path))
        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row

    def close(self) -> None:
        self.conn.close()

    def insert_memory_metrics(self, timestamp: int, metrics: Dict[str, Any]) -> None:
        columns = [
            "timestamp",
            "total_ram",
            "free_ram",
            "available_ram",
            "buffers",
            "cached",
            "swap_total",
            "swap_free",
            "page_faults",
            "huge_pages_total",
            "huge_pages_free",
            "dirty",
            "active",
            "inactive",
            "numa_stats",
            "buddy_stats",
            "slab_stats",
            "zone_stats",
            "collection_latency_ms",
            "collection_confidence",
        ]
        values = [
            timestamp,
            metrics.get("MemTotal"),
            metrics.get("MemFree"),
            metrics.get("MemAvailable"),
            metrics.get("Buffers"),
            metrics.get("Cached"),
            metrics.get("SwapTotal"),
            metrics.get("SwapFree"),
            metrics.get("pgfault"),
            metrics.get("HugePages_Total"),
            metrics.get("HugePages_Free"),
            metrics.get("Dirty"),
            metrics.get("Active"),
            metrics.get("Inactive"),
            json.dumps(metrics.get("numa_stats", {})),
            json.dumps(metrics.get("buddy_stats", {})),
            json.dumps(metrics.get("slab_stats", {})),
            json.dumps(metrics.get("zone_stats", {})),
            metrics.get("collection_latency_ms"),
            metrics.get("collection_confidence", 1.0),
        ]
        self.conn.execute(
            f"INSERT OR REPLACE INTO memory_metrics ({', '.join(columns)}) VALUES ({', '.join(['?'] * len(columns))})",
            values,
        )
        self.conn.commit()

    def insert_process_metrics(self, timestamp: int, processes: Iterable[Dict[str, Any]]) -> None:
        stmt = self.conn.prepare if hasattr(self.conn, "prepare") else None
        inserts = []
        for process in processes:
            inserts.append(
                (
                    timestamp,
                    process["pid"],
                    process["name"],
                    process["rss"],
                    process["vms"],
                    process["shared"],
                    process["swap"],
                    process["num_threads"],
                )
            )
        self.conn.executemany(
            "INSERT INTO process_metrics (timestamp, pid, name, rss, vms, shared, swap, num_threads) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            inserts,
        )
        self.conn.commit()

    def insert_graph_snapshot(
        self,
        timestamp: int,
        node_count: int,
        edge_count: int,
        data: bytes,
        build_latency_ms: float = None,
        graph_version: str = "kmkg-v1",
        metadata: Dict[str, Any] = None,
    ) -> None:
        self.conn.execute(
            """INSERT OR REPLACE INTO graph_snapshots
               (timestamp, node_count, edge_count, data, build_latency_ms, graph_version, metadata)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (timestamp, node_count, edge_count, data, build_latency_ms, graph_version, json.dumps(metadata or {})),
        )
        self.conn.commit()

    def insert_prediction(self, timestamp: int, prediction: Dict[str, float]) -> None:
        self.conn.execute(
            """INSERT OR REPLACE INTO predictions
               (timestamp, memory_pressure, fragmentation, swap_usage, huge_page_usage, numa_imbalance,
                memory_trend, future_memory_health, confidence, uncertainty, inference_latency_ms, model_version)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                timestamp,
                prediction["memory_pressure"],
                prediction["fragmentation"],
                prediction["swap_usage"],
                prediction["huge_page_usage"],
                prediction["numa_imbalance"],
                prediction.get("memory_trend"),
                prediction.get("future_memory_health"),
                prediction.get("confidence"),
                prediction.get("uncertainty"),
                prediction.get("inference_latency_ms"),
                prediction.get("model_version"),
            ),
        )
        self.conn.commit()

    def insert_graph_details(
        self,
        timestamp: int,
        nodes: Iterable[Dict[str, Any]],
        edges: Iterable[Dict[str, Any]],
        metadata: Dict[str, Any],
    ) -> None:
        self.conn.execute("DELETE FROM graph_nodes WHERE graph_timestamp = ?", (timestamp,))
        self.conn.execute("DELETE FROM graph_edges WHERE graph_timestamp = ?", (timestamp,))
        self.conn.executemany(
            """INSERT INTO graph_nodes (graph_timestamp, node_id, node_type, node_name, features)
               VALUES (?, ?, ?, ?, ?)""",
            [
                (
                    timestamp,
                    node["node_id"],
                    node["node_type"],
                    node["node_name"],
                    json.dumps(node.get("features", {})),
                )
                for node in nodes
            ],
        )
        self.conn.executemany(
            """INSERT INTO graph_edges
               (graph_timestamp, source_node_id, target_node_id, edge_type, edge_name, weight,
                memory_size, relationship_strength, metadata)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            [
                (
                    timestamp,
                    edge["source_node_id"],
                    edge["target_node_id"],
                    edge["edge_type"],
                    edge["edge_name"],
                    edge["weight"],
                    edge.get("memory_size"),
                    edge["relationship_strength"],
                    json.dumps(edge.get("metadata", {})),
                )
                for edge in edges
            ],
        )
        self.conn.execute(
            """INSERT OR REPLACE INTO graph_metadata
               (graph_timestamp, graph_version, kernel_version, node_count, edge_count, process_count,
                memory_pressure, swap_usage, huge_page_usage, build_latency_ms, metadata)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                timestamp,
                metadata.get("graph_version", "kmkg-v1"),
                metadata.get("kernel_version"),
                metadata.get("node_count"),
                metadata.get("edge_count"),
                metadata.get("process_count"),
                metadata.get("memory_pressure"),
                metadata.get("swap_usage"),
                metadata.get("huge_page_usage"),
                metadata.get("build_latency_ms"),
                json.dumps(metadata),
            ),
        )
        self.conn.commit()

    def insert_recommendation(
        self,
        timestamp: int,
        process_pid: int,
        action: str,
        utility: float,
        reason: str,
        confidence: float = None,
        expected_gain: float = None,
        risk_level: str = None,
        metadata: Dict[str, Any] = None,
    ) -> None:
        self.conn.execute(
            """INSERT INTO recommendations
               (timestamp, process_pid, action, utility, reason, confidence, expected_gain, risk_level, metadata)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                timestamp,
                process_pid,
                action,
                utility,
                reason,
                confidence,
                expected_gain,
                risk_level,
                json.dumps(metadata or {}),
            ),
        )
        self.conn.commit()

    def insert_event(
        self,
        timestamp: int,
        event_type: str,
        description: str,
        metadata: Dict[str, Any],
        severity: str = "info",
        confidence: float = None,
        recommendation: str = None,
        related_processes: Iterable[int] = None,
    ) -> None:
        self.conn.execute(
            """INSERT INTO events
               (timestamp, event_type, description, severity, confidence, recommendation, related_processes, metadata)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                timestamp,
                event_type,
                description,
                severity,
                confidence,
                recommendation,
                json.dumps(list(related_processes or [])),
                json.dumps(metadata),
            ),
        )
        self.conn.commit()

    def insert_workload_event(self, timestamp: int, workload_name: str, workload_type: str, duration: int, status: str, metadata: Dict[str, Any]) -> None:
        self.conn.execute(
            "INSERT INTO workload_events (timestamp, workload_name, workload_type, duration_seconds, status, metadata) VALUES (?, ?, ?, ?, ?, ?)",
            (timestamp, workload_name, workload_type, duration, status, json.dumps(metadata)),
        )
        self.conn.commit()

    def insert_temporal_sequence(self, seq_id: int, start_ts: int, end_ts: int, target_ts: int, hist_len: int, 
                                graph_count: int, labels: Dict[str, float]) -> None:
        self.conn.execute(
            """INSERT OR REPLACE INTO temporal_sequences 
               (sequence_id, start_timestamp, end_timestamp, target_timestamp, history_length, graph_count,
                memory_pressure, fragmentation, swap_usage, huge_page_usage, numa_imbalance)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (seq_id, start_ts, end_ts, target_ts, hist_len, graph_count,
             labels.get("memory_pressure", 0.0),
             labels.get("fragmentation", 0.0),
             labels.get("swap_usage", 0.0),
             labels.get("huge_page_usage", 0.0),
             labels.get("numa_imbalance", 0.0)),
        )
        self.conn.commit()

    def query_recent_metrics(self, limit: int = 100) -> List[sqlite3.Row]:
        cursor = self.conn.execute("SELECT * FROM memory_metrics ORDER BY timestamp DESC LIMIT ?", (limit,))
        return cursor.fetchall()

    def query_metrics_in_range(self, start_ts: int, end_ts: int) -> List[sqlite3.Row]:
        cursor = self.conn.execute(
            "SELECT * FROM memory_metrics WHERE timestamp BETWEEN ? AND ? ORDER BY timestamp ASC",
            (start_ts, end_ts)
        )
        return cursor.fetchall()

    def query_graph_snapshots_in_range(self, start_ts: int, end_ts: int) -> List[sqlite3.Row]:
        cursor = self.conn.execute(
            "SELECT timestamp, node_count, edge_count FROM graph_snapshots WHERE timestamp BETWEEN ? AND ? ORDER BY timestamp ASC",
            (start_ts, end_ts)
        )
        return cursor.fetchall()

    def query_temporal_sequences(self, limit: int = 100) -> List[sqlite3.Row]:
        cursor = self.conn.execute("SELECT * FROM temporal_sequences ORDER BY sequence_id DESC LIMIT ?", (limit,))
        return cursor.fetchall()

    def query_recent_predictions(self, limit: int = 20) -> List[sqlite3.Row]:
        cursor = self.conn.execute("SELECT * FROM predictions ORDER BY timestamp DESC LIMIT ?", (limit,))
        return cursor.fetchall()

    def query_recent_recommendations(self, limit: int = 20) -> List[sqlite3.Row]:
        cursor = self.conn.execute("SELECT * FROM recommendations ORDER BY timestamp DESC LIMIT ?", (limit,))
        return cursor.fetchall()

    def get_metadata(self, key: str) -> Optional[str]:
        cursor = self.conn.execute("SELECT value FROM training_metadata WHERE key = ?", (key,))
        row = cursor.fetchone()
        return row[0] if row else None

    def set_metadata(self, key: str, value: str) -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO training_metadata (key, value) VALUES (?, ?)",
            (key, value)
        )
        self.conn.commit()

    def count_graph_snapshots(self) -> int:
        cursor = self.conn.execute("SELECT COUNT(*) FROM graph_snapshots")
        return cursor.fetchone()[0]

    def count_temporal_sequences(self) -> int:
        cursor = self.conn.execute("SELECT COUNT(*) FROM temporal_sequences")
        return cursor.fetchone()[0]

    def count_memory_metrics(self) -> int:
        cursor = self.conn.execute("SELECT COUNT(*) FROM memory_metrics")
        return cursor.fetchone()[0]
