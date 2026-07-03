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

    def compute_utility(self, process: Dict, prediction: Dict[str, float]) -> Dict[str, float]:
        utilities = {
            "stay": float(prediction["memory_pressure"] * 0.4 + prediction["fragmentation"] * 0.2),
            "swap": float(prediction["swap_usage"] * self.swap_cost + process["swap"] * 0.001),
            "compact": float(prediction["fragmentation"] * 0.5 + self.delay_penalty),
            "use_huge_pages": float(prediction["huge_page_usage"] * -self.huge_page_reward + 0.2),
            "delay_allocation": float(prediction["memory_pressure"] * 0.2 + self.delay_penalty),
        }
        return utilities

    def recommend(self, process: Dict, prediction: Dict[str, float]) -> Dict[str, object]:
        utilities = self.compute_utility(process, prediction)
        action = min(utilities, key=utilities.get)
        return {
            "process_pid": process["pid"],
            "action": action,
            "utility": utilities[action],
            "reason": f"Selected {action} from utilities {utilities}",
        }

    def run(self) -> None:
        self.log.info("Game theory recommender started")
        while True:
            time.sleep(5)
