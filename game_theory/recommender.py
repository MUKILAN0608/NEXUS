import time
from typing import Dict, List

from database.access import DatabaseClient
from utils.logger import get_logger


class CongestionGameRecommender:
    def __init__(self, config: Dict):
        self.log = get_logger(self.__class__.__name__)
        self.db = DatabaseClient(config["game"]["sqlite_path"] if "sqlite_path" in config["game"] else config["collector"]["sqlite_path"])
        self.swap_cost = config["game"]["swap_cost"]
        self.huge_page_reward = config["game"]["huge_page_reward"]
        self.delay_penalty = config["game"]["delay_penalty"]
        self.max_iterations = int(config["game"].get("max_iterations", 8))

    def compute_utility(self, process: Dict, prediction: Dict[str, float]) -> Dict[str, float]:
        rss_gib = float(process.get("rss", 0)) / (1024**3)
        swap_gib = float(process.get("swap", 0)) / (1024**3)
        utilities = {
            "stay": float(prediction["memory_pressure"] * 0.4 + prediction["fragmentation"] * 0.2),
            "swap": float(prediction["swap_usage"] * self.swap_cost + swap_gib * 0.15),
            "compact": float(prediction["fragmentation"] * 0.5 + self.delay_penalty),
            "use_huge_pages": float(prediction["huge_page_usage"] * -self.huge_page_reward + 0.2),
            "delay_allocation": float(prediction["memory_pressure"] * 0.2 + self.delay_penalty + rss_gib * 0.01),
            "cache_reclaim": float(prediction["memory_pressure"] * 0.25 + prediction["swap_usage"] * 0.15),
        }
        return utilities

    def recommend(self, process: Dict, prediction: Dict[str, float]) -> Dict[str, object]:
        utilities = self.compute_utility(process, prediction)
        ranked = sorted(utilities.items(), key=lambda item: item[1])
        action, best_utility = ranked[0]
        next_best = ranked[1][1] if len(ranked) > 1 else best_utility
        expected_gain = max(0.0, next_best - best_utility)
        confidence = min(1.0, 0.5 + expected_gain)
        pressure = max(prediction["memory_pressure"], prediction["swap_usage"], prediction["fragmentation"])
        if pressure >= 0.85:
            risk_level = "critical"
        elif pressure >= 0.70:
            risk_level = "high"
        elif pressure >= 0.50:
            risk_level = "medium"
        else:
            risk_level = "low"
        return {
            "process_pid": process["pid"],
            "action": action,
            "utility": best_utility,
            "confidence": confidence,
            "expected_gain": expected_gain,
            "risk_level": risk_level,
            "reason": f"Selected {action} as lowest-cost strategy under congestion utilities",
            "metadata": {
                "utilities": utilities,
                "process_rss": process.get("rss", 0),
                "process_swap": process.get("swap", 0),
                "prediction": prediction,
            },
        }

    def equilibrium_recommendations(self, processes: List[Dict], prediction: Dict[str, float]) -> List[Dict[str, object]]:
        """Approximate a stable congestion-game profile with bounded best-response updates."""
        if not processes:
            return []

        strategies = {process["pid"]: "stay" for process in processes}
        utilities_by_pid = {}

        iterations_run = 0
        for iteration in range(max(self.max_iterations, 1)):
            iterations_run = iteration + 1
            changed = False
            strategy_counts = {}
            for action in strategies.values():
                strategy_counts[action] = strategy_counts.get(action, 0) + 1

            for process in processes:
                utilities = self.compute_utility(process, prediction)
                adjusted = {}
                for action, utility in utilities.items():
                    congestion = strategy_counts.get(action, 0) / max(len(processes), 1)
                    adjusted[action] = utility + congestion * 0.1
                best_action = min(adjusted, key=adjusted.get)
                utilities_by_pid[process["pid"]] = adjusted
                if strategies[process["pid"]] != best_action:
                    strategies[process["pid"]] = best_action
                    changed = True

            if not changed:
                break

        recommendations = []
        for process in processes:
            utilities = utilities_by_pid.get(process["pid"], self.compute_utility(process, prediction))
            ranked = sorted(utilities.items(), key=lambda item: item[1])
            action, best_utility = ranked[0]
            next_best = ranked[1][1] if len(ranked) > 1 else best_utility
            expected_gain = max(0.0, next_best - best_utility)
            pressure = max(prediction["memory_pressure"], prediction["swap_usage"], prediction["fragmentation"])
            if pressure >= 0.85:
                risk_level = "critical"
            elif pressure >= 0.70:
                risk_level = "high"
            elif pressure >= 0.50:
                risk_level = "medium"
            else:
                risk_level = "low"
            recommendations.append(
                {
                    "process_pid": process["pid"],
                    "action": action,
                    "utility": best_utility,
                    "confidence": min(1.0, 0.55 + expected_gain),
                    "expected_gain": expected_gain,
                    "risk_level": risk_level,
                    "reason": "Selected from bounded best-response congestion-game equilibrium",
                    "metadata": {
                        "utilities": utilities,
                        "strategy_profile": strategies,
                        "iterations": iterations_run,
                        "process_rss": process.get("rss", 0),
                        "process_swap": process.get("swap", 0),
                        "prediction": prediction,
                    },
                }
            )
        return recommendations

    def run(self) -> None:
        self.log.info("Game theory recommender started")
        while True:
            time.sleep(5)
