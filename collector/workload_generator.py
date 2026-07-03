"""Workload generator for creating realistic Linux memory scenarios."""
import subprocess
import time
from typing import Dict, List

from database.access import DatabaseClient
from utils.logger import get_logger


WORKLOAD_PROFILES = {
    "idle": {
        "duration": 30,
        "commands": [],
        "description": "System idle with minimal load"
    },
    "memory_pressure": {
        "duration": 60,
        "commands": [
            ["stress-ng", "--vm", "2", "--vm-bytes", "4G", "--timeout", "60s"]
        ],
        "description": "Sustained memory pressure"
    },
    "swap_intensive": {
        "duration": 60,
        "commands": [
            ["stress-ng", "--vm", "1", "--vm-bytes", "8G", "--vm-method", "mmap", "--timeout", "60s"]
        ],
        "description": "Heavy swap activity"
    },
    "page_fault_intensive": {
        "duration": 60,
        "commands": [
            ["stress-ng", "--vm", "4", "--vm-method", "randwr", "--timeout", "60s"]
        ],
        "description": "High page fault rate"
    },
    "huge_page_intensive": {
        "duration": 60,
        "commands": [
            ["stress-ng", "--vm", "2", "--vm-bytes", "2G", "--timeout", "60s"]
        ],
        "description": "Huge page allocation and usage"
    },
    "numa_memory": {
        "duration": 60,
        "commands": [
            ["stress-ng", "--numa", "2", "--timeout", "60s"]
        ],
        "description": "NUMA memory access patterns"
    },
    "mixed_cpu_memory": {
        "duration": 60,
        "commands": [
            ["stress-ng", "--vm", "1", "--vm-bytes", "2G", "--cpu", "2", "--timeout", "60s"]
        ],
        "description": "Mixed CPU and memory load"
    },
    "cache_intensive": {
        "duration": 60,
        "commands": [
            ["stress-ng", "--cache", "2", "--cache-level", "3", "--timeout", "60s"]
        ],
        "description": "Cache-intensive operations"
    },
    "disk_io": {
        "duration": 60,
        "commands": [
            ["stress-ng", "--io", "2", "--timeout", "60s"]
        ],
        "description": "Disk I/O operations"
    },
    "random_mixed": {
        "duration": 90,
        "commands": [
            ["stress-ng", "--vm", "1", "--vm-bytes", "2G", "--cpu", "1", "--io", "1", "--timeout", "90s"]
        ],
        "description": "Random mixed workload"
    },
}


class WorkloadGenerator:
    """Generates realistic Linux memory workloads."""

    def __init__(self, config: Dict):
        self.log = get_logger(self.__class__.__name__)
        self.db = DatabaseClient(config["collector"]["sqlite_path"])
        self.workload_order = list(WORKLOAD_PROFILES.keys())

    def _record_workload_event(self, name: str, wtype: str, duration: int, status: str, metadata: Dict = None) -> None:
        """Record workload start/stop in database."""
        if metadata is None:
            metadata = {}
        timestamp = int(time.time())
        self.db.insert_workload_event(timestamp, name, wtype, duration, status, metadata)
        self.log.info("Recorded workload %s (%s) status=%s", name, wtype, status)

    def _execute_workload(self, profile_name: str, profile: Dict) -> bool:
        """Execute a single workload profile."""
        self.log.info("Starting workload: %s - %s", profile_name, profile["description"])
        self._record_workload_event(profile_name, "workload_start", profile["duration"], "started", {})
        
        try:
            if not profile["commands"]:
                self.log.info("Workload %s is idle (no commands)", profile_name)
                time.sleep(profile["duration"])
            else:
                for cmd in profile["commands"]:
                    self.log.info("Executing: %s", " ".join(cmd))
                    subprocess.run(cmd, check=False, timeout=profile["duration"] + 10)
            
            self._record_workload_event(profile_name, "workload_end", profile["duration"], "completed", {})
            self.log.info("Workload %s completed", profile_name)
            return True
        except Exception as exc:
            self.log.exception("Workload %s failed: %s", profile_name, exc)
            self._record_workload_event(profile_name, "workload_error", profile["duration"], "failed", {"error": str(exc)})
            return False

    def run_all_workloads(self) -> None:
        """Execute all workload profiles sequentially."""
        self.log.info("Starting comprehensive workload generation sequence")
        for profile_name in self.workload_order:
            profile = WORKLOAD_PROFILES[profile_name]
            self._execute_workload(profile_name, profile)
            time.sleep(5)  # Cool down between workloads
        self.log.info("Workload generation sequence completed")

    def run_single_workload(self, profile_name: str) -> bool:
        """Execute a single workload profile."""
        if profile_name not in WORKLOAD_PROFILES:
            self.log.error("Unknown workload profile: %s", profile_name)
            return False
        profile = WORKLOAD_PROFILES[profile_name]
        return self._execute_workload(profile_name, profile)
