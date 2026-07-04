import os
import time
import io
from typing import Dict, List

import torch
from utils.config import load_config
from utils.logger import get_logger
from models.gnn import TemporalGraphSAGE
from database.access import DatabaseClient
from game_theory.recommender import CongestionGameRecommender
from graph.builder import GraphBuilder
from torch_geometric.data import Data


class InferenceService:
    def __init__(self, config: Dict):
        self.log = get_logger(self.__class__.__name__)
        self.config = config
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.model = TemporalGraphSAGE(
            in_channels=5,
            hidden_channels=config["model"]["hidden_channels"],
            num_layers=config["model"]["num_layers"],
            out_channels=5,
        ).to(self.device)
        self.db = DatabaseClient(config["dataset"]["sqlite_path"])
        self.interval = int(config.get("inference", {}).get("interval_seconds", 5))
        self.max_snapshots_per_cycle = int(config.get("inference", {}).get("max_snapshots_per_cycle", 20))
        self.recommendation_interval = int(config.get("inference", {}).get("recommendation_interval_seconds", 30))
        self.checkpoint_path = config["model"]["checkpoint_path"]
        self.model_version = "untrained"
        self.validation_loss = None
        self.recommender = CongestionGameRecommender(config)
        self._load_model()

    def _load_model(self) -> None:
        if not os.path.exists(self.checkpoint_path):
            self.log.warning("Model checkpoint not found at %s; using untrained model", self.checkpoint_path)
            return
        checkpoint = torch.load(self.checkpoint_path, map_location=self.device)
        state_dict = checkpoint.get("model_state_dict", checkpoint) if isinstance(checkpoint, dict) else checkpoint
        self.model.load_state_dict(state_dict)
        self.model.eval()
        if isinstance(checkpoint, dict) and "epoch" in checkpoint:
            self.validation_loss = checkpoint.get("val_loss")
            self.model_version = f"checkpoint-epoch-{checkpoint.get('epoch')}"
            self.log.info(
                "Loaded model checkpoint from %s (epoch=%s, val_loss=%s)",
                self.checkpoint_path,
                checkpoint.get("epoch"),
                checkpoint.get("val_loss"),
            )
        else:
            self.model_version = "legacy-state-dict"
            self.log.info("Loaded model checkpoint from %s", self.checkpoint_path)

    def infer(self, data: Data) -> Dict[str, float]:
        data = data.to(self.device)
        if not hasattr(data, "batch") or data.batch is None:
            data.batch = torch.zeros(data.num_nodes, dtype=torch.long, device=self.device)
        with torch.no_grad():
            out = self.model(data.x, data.edge_index, data.batch)
        out = torch.clamp(out, 0.0, 1.0)
        return {
            "memory_pressure": float(out[0, 0].item()),
            "fragmentation": float(out[0, 1].item()),
            "swap_usage": float(out[0, 2].item()),
            "huge_page_usage": float(out[0, 3].item()),
            "numa_imbalance": float(out[0, 4].item()),
        }

    def _load_snapshot(self, blob: bytes) -> Data:
        return torch.load(io.BytesIO(blob), weights_only=False)

    def _recent_pressure_trend(self, timestamp: int) -> float:
        rows = self.db.conn.execute(
            """
            SELECT total_ram, available_ram, free_ram
            FROM memory_metrics
            WHERE timestamp <= ?
            ORDER BY timestamp DESC
            LIMIT 5
            """,
            (timestamp,),
        ).fetchall()
        pressures: List[float] = []
        for row in reversed(rows):
            total = row["total_ram"] or 0
            available = row["available_ram"] if row["available_ram"] is not None else row["free_ram"]
            if total:
                pressures.append(max(0.0, min(1.0, (total - (available or 0)) / total)))
        if len(pressures) < 2:
            return 0.0
        return max(-1.0, min(1.0, pressures[-1] - pressures[0]))

    def _annotate_prediction(self, timestamp: int, prediction: Dict[str, float], latency_ms: float) -> Dict[str, float]:
        trend = self._recent_pressure_trend(timestamp)
        stress = max(
            prediction["memory_pressure"],
            prediction["fragmentation"],
            prediction["swap_usage"],
            prediction["numa_imbalance"],
        )
        validation_penalty = min(0.5, float(self.validation_loss or 0.05) * 10)
        uncertainty = min(1.0, validation_penalty + abs(trend) * 0.25)
        confidence = max(0.0, min(1.0, 1.0 - uncertainty))
        prediction.update(
            {
                "memory_trend": trend,
                "future_memory_health": max(0.0, min(1.0, 1.0 - stress)),
                "confidence": confidence,
                "uncertainty": uncertainty,
                "inference_latency_ms": latency_ms,
                "model_version": self.model_version,
            }
        )
        return prediction

    def _top_processes(self, timestamp: int, limit: int = 5) -> List[Dict]:
        ts_row = self.db.conn.execute(
            "SELECT MAX(timestamp) FROM process_metrics WHERE timestamp <= ?",
            (timestamp,),
        ).fetchone()
        process_timestamp = ts_row[0] if ts_row else None
        if process_timestamp is None:
            ts_row = self.db.conn.execute("SELECT MAX(timestamp) FROM process_metrics").fetchone()
            process_timestamp = ts_row[0] if ts_row else None
        if process_timestamp is None:
            return []
        rows = self.db.conn.execute(
            """
            SELECT pid, name, rss, vms, shared, swap, num_threads
            FROM process_metrics
            WHERE timestamp = ?
            ORDER BY rss DESC
            LIMIT ?
            """,
            (process_timestamp, limit),
        ).fetchall()
        return [dict(row) for row in rows]

    def _severity(self, value: float) -> str:
        if value >= 0.90:
            return "critical"
        if value >= 0.75:
            return "high"
        if value >= 0.60:
            return "medium"
        return "info"

    def _emit_events(self, timestamp: int, prediction: Dict[str, float], top_processes: List[Dict]) -> None:
        event_specs = [
            ("HIGH_MEMORY_PRESSURE", "memory_pressure", 0.75, "Consider cache reclaim, compaction, or delaying large allocations."),
            ("ALLOCATOR_FRAGMENTATION", "fragmentation", 0.70, "Consider memory compaction and allocator pressure inspection."),
            ("HIGH_SWAP", "swap_usage", 0.50, "Inspect swap-heavy processes and consider reducing memory pressure."),
            ("NUMA_IMBALANCE", "numa_imbalance", 0.70, "Inspect NUMA locality and migration candidates."),
        ]
        related = [process["pid"] for process in top_processes]
        for event_type, key, threshold, recommendation in event_specs:
            value = float(prediction.get(key) or 0.0)
            if value < threshold:
                continue
            recent = self.db.conn.execute(
                """
                SELECT 1 FROM events
                WHERE event_type = ? AND timestamp >= ?
                LIMIT 1
                """,
                (event_type, timestamp - 60),
            ).fetchone()
            if recent:
                continue
            self.db.insert_event(
                timestamp,
                event_type,
                f"{event_type} detected from predictive memory state ({key}={value:.3f})",
                {
                    "metric": key,
                    "value": value,
                    "threshold": threshold,
                    "model_version": self.model_version,
                },
                severity=self._severity(value),
                confidence=prediction.get("confidence"),
                recommendation=recommendation,
                related_processes=related,
            )

    def _emit_recommendations(self, timestamp: int, prediction: Dict[str, float], top_processes: List[Dict]) -> None:
        if not top_processes:
            return
        recommendations = self.recommender.equilibrium_recommendations(top_processes, prediction)
        for rec in recommendations:
            recent = self.db.conn.execute(
                """
                SELECT 1 FROM recommendations
                WHERE process_pid = ? AND action = ? AND timestamp >= ?
                LIMIT 1
                """,
                (rec["process_pid"], rec["action"], timestamp - self.recommendation_interval),
            ).fetchone()
            if recent:
                continue
            self.db.insert_recommendation(
                timestamp,
                rec["process_pid"],
                rec["action"],
                rec["utility"],
                rec["reason"],
                confidence=rec["confidence"],
                expected_gain=rec["expected_gain"],
                risk_level=rec["risk_level"],
                metadata=rec["metadata"],
            )

    def _latest_unpredicted_snapshot(self):
        return self.db.conn.execute(
            """
            SELECT graph_snapshots.timestamp, graph_snapshots.data
            FROM graph_snapshots
            LEFT JOIN predictions ON predictions.timestamp = graph_snapshots.timestamp
            WHERE predictions.timestamp IS NULL
            ORDER BY graph_snapshots.timestamp ASC
            LIMIT 1
            """
        ).fetchone()

    def _ensure_snapshot_available(self) -> None:
        if self.db.count_graph_snapshots() > 0:
            return
        self.log.warning("No graph snapshots found; building an initial live snapshot")
        GraphBuilder(self.config).build_snapshot()

    def process_once(self) -> bool:
        self._ensure_snapshot_available()
        row = self._latest_unpredicted_snapshot()
        if row is None:
            return False

        timestamp = int(row["timestamp"])
        try:
            start_time = time.perf_counter()
            prediction = self.infer(self._load_snapshot(row["data"]))
            prediction = self._annotate_prediction(timestamp, prediction, (time.perf_counter() - start_time) * 1000)
            self.db.insert_prediction(timestamp, prediction)
            top_processes = self._top_processes(timestamp)
            self._emit_events(timestamp, prediction, top_processes)
            self._emit_recommendations(timestamp, prediction, top_processes)
            self.log.info(
                "Prediction saved ts=%s memory_pressure=%.4f fragmentation=%.4f swap_usage=%.4f confidence=%.4f",
                timestamp,
                prediction["memory_pressure"],
                prediction["fragmentation"],
                prediction["swap_usage"],
                prediction["confidence"],
            )
            return True
        except Exception as exc:
            self.log.exception("Prediction failed for snapshot %s: %s", timestamp, exc)
            return False

    def process_pending(self) -> int:
        processed = 0
        for _ in range(max(1, self.max_snapshots_per_cycle)):
            if not self.process_once():
                break
            processed += 1
        return processed

    def run(self) -> None:
        self.log.info("Inference service started")
        while True:
            processed = self.process_pending()
            time.sleep(0.02 if processed else self.interval)


def main() -> None:
    config = load_config("./config/default.yaml")
    service = InferenceService(config)
    service.run()


if __name__ == "__main__":
    main()
