import json
import time
from datetime import datetime
from typing import Dict, List

from database.access import DatabaseClient
from utils.logger import get_logger
from utils.system import SystemInspector


class MemoryCollector:
    def __init__(self, config: Dict):
        self.log = get_logger(self.__class__.__name__)
        self.interval = config["collector"]["interval_seconds"]
        self.db = DatabaseClient(config["collector"]["sqlite_path"])
        self.metrics_to_collect = config["collector"].get("metrics", [])

    def collect(self) -> None:
        timestamp = int(time.time())
        self.log.info("Collecting system memory metrics at %s", datetime.utcfromtimestamp(timestamp).isoformat())
        meminfo = SystemInspector.parse_meminfo()
        vmstat = SystemInspector.parse_vmstat()
        zoneinfo = SystemInspector.parse_zoneinfo()
        slabinfo = SystemInspector.parse_slabinfo()
        numa_stats = SystemInspector.parse_numastat()
        processes = SystemInspector.collect_process_memory(limit=50)
        buddy_stats = self._parse_buddy_stats()
        memory_metrics = {
            **meminfo,
            **vmstat,
            "zone_stats": zoneinfo,
            "slab_stats": slabinfo,
            "numa_stats": numa_stats,
            "buddy_stats": buddy_stats,
        }
        self.db.insert_memory_metrics(timestamp, memory_metrics)
        self.db.insert_process_metrics(timestamp, processes)
        self.log.info("Saved memory and process metrics with %d processes", len(processes))

    def _parse_buddy_stats(self) -> Dict[str, int]:
        buddy = {}
        try:
            raw = SystemInspector.read_proc_file("/proc/buddyinfo")
            for line in raw.splitlines():
                parts = line.split()
                if len(parts) < 4:
                    continue
                zone = parts[2]
                counts = [int(value) for value in parts[3:]]
                buddy[f"{zone}"] = sum(counts)
        except FileNotFoundError:
            self.log.warning("/proc/buddyinfo not available")
        return buddy

    def run(self) -> None:
        while True:
            try:
                self.collect()
            except Exception as exc:
                self.log.exception("Collector error: %s", exc)
            time.sleep(self.interval)
