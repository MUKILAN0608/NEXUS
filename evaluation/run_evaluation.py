"""Evaluation report generation for prediction quality and runtime overhead."""
import csv
import json
import math
from pathlib import Path
from typing import Dict, List

import numpy as np

from database.access import DatabaseClient
from utils.config import load_config
from utils.logger import get_logger


TARGETS = [
    "memory_pressure",
    "fragmentation",
    "swap_usage",
    "huge_page_usage",
    "numa_imbalance",
]


class Evaluator:
    def __init__(self, config: Dict):
        self.log = get_logger(self.__class__.__name__)
        self.config = config
        self.db = DatabaseClient(config["collector"]["sqlite_path"])
        self.output_dir = Path(config.get("evaluation", {}).get("output_dir", "./data/evaluation"))
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def _joined_prediction_rows(self) -> List[dict]:
        rows = self.db.conn.execute(
            """
            SELECT
                p.timestamp,
                p.memory_pressure AS pred_memory_pressure,
                p.fragmentation AS pred_fragmentation,
                p.swap_usage AS pred_swap_usage,
                p.huge_page_usage AS pred_huge_page_usage,
                p.numa_imbalance AS pred_numa_imbalance,
                p.confidence,
                p.uncertainty,
                p.inference_latency_ms,
                t.memory_pressure AS true_memory_pressure,
                t.fragmentation AS true_fragmentation,
                t.swap_usage AS true_swap_usage,
                t.huge_page_usage AS true_huge_page_usage,
                t.numa_imbalance AS true_numa_imbalance
            FROM predictions p
            JOIN temporal_sequences t ON t.target_timestamp = p.timestamp
            ORDER BY p.timestamp ASC
            """
        ).fetchall()
        return [dict(row) for row in rows]

    def _metric_summary(self, rows: List[dict]) -> Dict[str, Dict[str, float]]:
        summary = {}
        for target in TARGETS:
            pairs = [
                (row[f"pred_{target}"], row[f"true_{target}"])
                for row in rows
                if row[f"pred_{target}"] is not None and row[f"true_{target}"] is not None
            ]
            predicted = np.array([pred for pred, _ in pairs], dtype=float)
            actual = np.array([true for _, true in pairs], dtype=float)
            if len(predicted) == 0:
                summary[target] = {"mae": None, "rmse": None, "r2": None, "samples": 0}
                continue
            error = predicted - actual
            mae = float(np.mean(np.abs(error)))
            rmse = float(math.sqrt(np.mean(error**2)))
            denominator = float(np.sum((actual - np.mean(actual)) ** 2))
            r2 = float(1.0 - (np.sum(error**2) / denominator)) if denominator > 0 else None
            summary[target] = {
                "mae": mae,
                "rmse": rmse,
                "r2": r2,
                "samples": int(len(predicted)),
            }
        return summary

    def _runtime_summary(self, rows: List[dict]) -> Dict[str, float]:
        if not rows:
            return {
                "mean_confidence": None,
                "mean_uncertainty": None,
                "mean_inference_latency_ms": None,
                "samples": 0,
            }
        return {
            "mean_confidence": float(np.mean([row["confidence"] or 0.0 for row in rows])),
            "mean_uncertainty": float(np.mean([row["uncertainty"] or 0.0 for row in rows])),
            "mean_inference_latency_ms": float(np.mean([row["inference_latency_ms"] or 0.0 for row in rows])),
            "samples": len(rows),
        }

    def _write_csv(self, rows: List[dict]) -> Path:
        path = self.output_dir / "prediction_evaluation_rows.csv"
        if not rows:
            path.write_text("", encoding="utf-8")
            return path
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        return path

    def _write_json(self, report: Dict) -> Path:
        path = self.output_dir / "evaluation_report.json"
        path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        return path

    def _write_text(self, report: Dict) -> Path:
        path = self.output_dir / "evaluation_report.txt"
        lines = [
            "GRAPH MEMORY INTELLIGENCE EVALUATION REPORT",
            "",
            f"samples: {report['runtime']['samples']}",
            f"mean_confidence: {report['runtime']['mean_confidence']}",
            f"mean_uncertainty: {report['runtime']['mean_uncertainty']}",
            f"mean_inference_latency_ms: {report['runtime']['mean_inference_latency_ms']}",
            "",
            "Per-target metrics:",
        ]
        for target, metrics in report["targets"].items():
            lines.append(
                f"  {target}: samples={metrics['samples']} mae={metrics['mae']} rmse={metrics['rmse']} r2={metrics['r2']}"
            )
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return path

    def run(self) -> Dict:
        rows = self._joined_prediction_rows()
        report = {
            "targets": self._metric_summary(rows),
            "runtime": self._runtime_summary(rows),
        }
        csv_path = self._write_csv(rows)
        json_path = self._write_json(report)
        text_path = self._write_text(report)
        self.log.info("Evaluation rows written to %s", csv_path)
        self.log.info("Evaluation JSON written to %s", json_path)
        self.log.info("Evaluation text report written to %s", text_path)
        return report


def main() -> int:
    evaluator = Evaluator(load_config("./config/default.yaml"))
    evaluator.run()
    evaluator.db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
