import subprocess
import time
from pathlib import Path
from typing import Dict

from utils.config import load_config
from utils.logger import get_logger
from database.access import DatabaseClient


class Evaluator:
    def __init__(self, config: Dict):
        self.log = get_logger(self.__class__.__name__)
        self.config = config
        self.db = DatabaseClient(config["collector"]["sqlite_path"])

    def generate_workload(self) -> None:
        self.log.info("Generating synthetic memory workload")
        subprocess.run(["stress-ng", "--vm", "2", "--vm-bytes", "2G", "--timeout", "30s"], check=True)
        subprocess.run(["stress-ng", "--hdd", "1", "--timeout", "30s"], check=True)

    def record_metrics(self) -> None:
        rows = self.db.query_recent_metrics(limit=20)
        self.log.info("Collected %d metric rows for evaluation", len(rows))

    def run(self) -> None:
        self.generate_workload()
        self.record_metrics()
        time.sleep(5)


def main() -> None:
    config = load_config("./config/default.yaml")
    evaluator = Evaluator(config)
    evaluator.run()


if __name__ == "__main__":
    main()
