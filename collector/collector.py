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

    def _optional_metric(self, name: str, parser, default):
        try:
            return parser(), True
        except (FileNotFoundError, PermissionError, OSError) as exc:
            self.log.debug("Optional collector source %s unavailable: %s", name, exc)
            return default, False
        except Exception as exc:
            self.log.warning("Collector source %s failed: %s", name, exc)
            return default, False

    def collect(self) -> None:
        start_time = time.perf_counter()
        timestamp = int(time.time())
        self.log.info("Collecting system memory metrics at %s", datetime.utcfromtimestamp(timestamp).isoformat())
        sources = [
            self._optional_metric("meminfo", SystemInspector.parse_meminfo, {}),
            self._optional_metric("vmstat", SystemInspector.parse_vmstat, {}),
            self._optional_metric("zoneinfo", SystemInspector.parse_zoneinfo, {}),
            self._optional_metric("slabinfo", SystemInspector.parse_slabinfo, {}),
            self._optional_metric("numastat", SystemInspector.parse_numastat, {}),
            self._optional_metric("process_memory", lambda: SystemInspector.collect_process_memory(limit=50), []),
            self._optional_metric("buddyinfo", self._parse_buddy_stats, {}),
        ]
        meminfo, vmstat, zoneinfo, slabinfo, numa_stats, processes, buddy_stats = [item[0] for item in sources]
        confidence = sum(1 for _, ok in sources if ok) / len(sources)
        memory_metrics = {
            **meminfo,
            **vmstat,
            "zone_stats": zoneinfo,
            "slab_stats": slabinfo,
            "numa_stats": numa_stats,
            "buddy_stats": buddy_stats,
            "collection_latency_ms": (time.perf_counter() - start_time) * 1000,
            "collection_confidence": confidence,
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
                if len(parts) < 5:
                    continue
                zone = parts[3]
                counts = [int(value) for value in parts[4:] if value.isdigit()]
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
