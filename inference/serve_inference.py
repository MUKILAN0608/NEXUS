import os
import time
import io
from typing import Dict

import torch
from utils.config import load_config
from utils.logger import get_logger
from models.gnn import TemporalGraphSAGE
from database.access import DatabaseClient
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
        self.checkpoint_path = config["model"]["checkpoint_path"]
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
            self.log.info(
                "Loaded model checkpoint from %s (epoch=%s, val_loss=%s)",
                self.checkpoint_path,
                checkpoint.get("epoch"),
                checkpoint.get("val_loss"),
            )
        else:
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
            prediction = self.infer(self._load_snapshot(row["data"]))
            self.db.insert_prediction(timestamp, prediction)
            self.log.info(
                "Prediction saved ts=%s memory_pressure=%.4f fragmentation=%.4f swap_usage=%.4f",
                timestamp,
                prediction["memory_pressure"],
                prediction["fragmentation"],
                prediction["swap_usage"],
            )
            return True
        except Exception as exc:
            self.log.exception("Prediction failed for snapshot %s: %s", timestamp, exc)
            return False

    def run(self) -> None:
        self.log.info("Inference service started")
        while True:
            processed = self.process_once()
            time.sleep(0.1 if processed else self.interval)


def main() -> None:
    config = load_config("./config/default.yaml")
    service = InferenceService(config)
    service.run()


if __name__ == "__main__":
    main()
