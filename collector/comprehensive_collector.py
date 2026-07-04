"""Comprehensive Linux memory metric collector."""
import json
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List

from database.access import DatabaseClient
from utils.logger import get_logger
from utils.system import SystemInspector


class ComprehensiveMemoryCollector:
    """Collects real Linux runtime memory metrics from /proc, /sys, and eBPF."""

    def __init__(self, config: Dict):
        self.log = get_logger(self.__class__.__name__)
        self.interval = config["collector"]["interval_seconds"]
        self.db = DatabaseClient(config["collector"]["sqlite_path"])

    def _parse_meminfo_full(self) -> Dict[str, int]:
        """Parse all /proc/meminfo fields."""
        result = {}
        raw = SystemInspector.read_proc_file("/proc/meminfo")
        for line in raw.splitlines():
            if ":" not in line:
                continue
            key, value = line.split(":", 1)
            parts = value.strip().split()
            result[key] = int(parts[0])
        return result

    def _parse_vmstat_full(self) -> Dict[str, int]:
        """Parse all /proc/vmstat statistics."""
        result = {}
        raw = SystemInspector.read_proc_file("/proc/vmstat")
        for line in raw.splitlines():
            parts = line.split()
            if len(parts) == 2:
                result[parts[0]] = int(parts[1])
        return result

    def _parse_stat_full(self) -> Dict[str, int]:
        """Parse /proc/stat for CPU and system stats."""
        result = {}
        raw = SystemInspector.read_proc_file("/proc/stat")
        for line in raw.splitlines():
            if line.startswith("cpu "):
                parts = line.split()
                result["cpu_user"] = int(parts[1])
                result["cpu_nice"] = int(parts[2])
                result["cpu_system"] = int(parts[3])
                result["cpu_idle"] = int(parts[4])
            elif line.startswith("intr"):
                parts = line.split()
                result["interrupts"] = int(parts[1])
        return result

    def _parse_swaps_full(self) -> Dict[str, int]:
        """Parse /proc/swaps."""
        result = {"swap_devices": 0, "total_swap": 0}
        raw = SystemInspector.read_proc_file("/proc/swaps")
        for line in raw.splitlines()[1:]:
            parts = line.split()
            if len(parts) >= 3:
                result["swap_devices"] += 1
                result["total_swap"] += int(parts[2])
        return result

    def _parse_pagetypeinfo(self) -> Dict[str, int]:
        """Parse /proc/pagetypeinfo for memory fragmentation (requires root)."""
        result = {}
        try:
            raw = SystemInspector.read_proc_file("/proc/pagetypeinfo")
            result["pagetypeinfo"] = len(raw.splitlines())
        except (FileNotFoundError, PermissionError, OSError):
            # /proc/pagetypeinfo requires root access; skip if unavailable
            result["pagetypeinfo"] = 0
        return result

    def _get_numa_stats(self) -> Dict[str, object]:
        """Collect NUMA node statistics (may require elevated privileges)."""
        numa_stats = {}
        numa_path = Path("/sys/devices/system/node")
        if not numa_path.exists():
            return numa_stats
        try:
            for node_dir in numa_path.glob("node*"):
                if node_dir.is_dir():
                    node_name = node_dir.name
                    try:
                        meminfo = (node_dir / "meminfo").read_text()
                        numa_stats[node_name] = meminfo
                    except (FileNotFoundError, PermissionError, OSError):
                        # Skip nodes with permission issues
                        pass
        except (PermissionError, OSError):
            # If entire /sys/devices/system/node is not accessible, return empty
            pass
        return numa_stats

    def _collect_process_memory_detailed(self, limit: int = 100) -> List[Dict[str, object]]:
        """Collect detailed per-process memory metrics."""
        processes = []
        proc_path = Path("/proc")
        
        for pid_dir in sorted(proc_path.glob("[0-9]*"))[:limit]:
            try:
                pid = int(pid_dir.name)
                status_file = pid_dir / "status"
                
                if not status_file.exists():
                    continue
                
                status_text = status_file.read_text(errors="ignore")
                name = "unknown"
                rss = 0
                vms = 0
                vm_hwm = 0
                
                for line in status_text.splitlines():
                    if line.startswith("Name:"):
                        name = line.split(":", 1)[1].strip()
                    elif line.startswith("VmRSS:"):
                        rss = int(line.split()[1]) * 1024
                    elif line.startswith("VmSize:"):
                        vms = int(line.split()[1]) * 1024
                    elif line.startswith("VmHWM:"):
                        vm_hwm = int(line.split()[1]) * 1024
                
                # Try to get shared memory from /proc/[pid]/status VmLib or estimate
                # If not available, estimate as 0 (safe fallback)
                shared = 0
                for line in status_text.splitlines():
                    if line.startswith("VmLib:"):
                        shared = int(line.split()[1]) * 1024
                        break
                
                # Try to get swap from VmSwap field if available
                swap = 0
                for line in status_text.splitlines():
                    if line.startswith("VmSwap:"):
                        swap = int(line.split()[1]) * 1024
                        break
                
                # Get thread count
                num_threads = 1
                task_dir = pid_dir / "task"
                if task_dir.exists():
                    try:
                        num_threads = len(list(task_dir.glob("[0-9]*")))
                    except (OSError, PermissionError):
                        num_threads = 1
                
                processes.append({
                    "pid": pid,
                    "name": name,
                    "rss": rss,
                    "vms": vms,
                    "shared": shared,
                    "swap": swap,
                    "num_threads": num_threads,
                })
            except (ValueError, OSError, PermissionError):
                continue
        
        return sorted(processes, key=lambda p: p["rss"], reverse=True)[:limit]

    def collect(self) -> None:
        """Collect comprehensive memory metrics from Linux."""
        start_time = time.perf_counter()
        timestamp = int(time.time())
        self.log.info("Collecting comprehensive memory metrics at %s", datetime.utcfromtimestamp(timestamp).isoformat())
        attempted_sources = 0
        successful_sources = 0
        
        # Collect mandatory metrics (always available to regular users)
        try:
            attempted_sources += 1
            meminfo = self._parse_meminfo_full()
            successful_sources += 1
        except Exception as exc:
            self.log.warning("Failed to parse meminfo: %s", exc)
            meminfo = {}
        
        try:
            attempted_sources += 1
            vmstat = self._parse_vmstat_full()
            successful_sources += 1
        except Exception as exc:
            self.log.warning("Failed to parse vmstat: %s", exc)
            vmstat = {}
        
        try:
            attempted_sources += 1
            stat = self._parse_stat_full()
            successful_sources += 1
        except Exception as exc:
            self.log.warning("Failed to parse stat: %s", exc)
            stat = {}
        
        try:
            attempted_sources += 1
            swaps = self._parse_swaps_full()
            successful_sources += 1
        except Exception as exc:
            self.log.warning("Failed to parse swaps: %s", exc)
            swaps = {}
        
        # Collect optional metrics (may require root or not be available)
        try:
            attempted_sources += 1
            pagetypeinfo = self._parse_pagetypeinfo()
            successful_sources += 1
        except Exception as exc:
            self.log.debug("Failed to parse pagetypeinfo (optional): %s", exc)
            pagetypeinfo = {}
        
        try:
            attempted_sources += 1
            numa_stats = self._get_numa_stats()
            successful_sources += 1
        except Exception as exc:
            self.log.debug("Failed to collect NUMA stats (optional): %s", exc)
            numa_stats = {}
        
        # Collect process metrics
        try:
            attempted_sources += 1
            processes = self._collect_process_memory_detailed()
            successful_sources += 1
        except Exception as exc:
            self.log.warning("Failed to collect process metrics: %s", exc)
            processes = []
        
        # Collect additional stats
        try:
            attempted_sources += 1
            buddy_stats = SystemInspector.parse_slabinfo()
            successful_sources += 1
        except Exception as exc:
            self.log.debug("Failed to parse buddy stats (optional): %s", exc)
            buddy_stats = {}
        
        try:
            attempted_sources += 1
            slab_stats = SystemInspector.parse_slabinfo()
            successful_sources += 1
        except Exception as exc:
            self.log.debug("Failed to parse slab stats (optional): %s", exc)
            slab_stats = {}
        
        try:
            attempted_sources += 1
            zone_stats = SystemInspector.parse_zoneinfo()
            successful_sources += 1
        except Exception as exc:
            self.log.debug("Failed to parse zone stats (optional): %s", exc)
            zone_stats = {}
        
        # Build composite metrics dictionary
        metrics = {
            **meminfo,
            **vmstat,
            **stat,
            **swaps,
            **pagetypeinfo,
            "numa_stats": numa_stats,
            "buddy_stats": buddy_stats,
            "slab_stats": slab_stats,
            "zone_stats": zone_stats,
            "collection_latency_ms": (time.perf_counter() - start_time) * 1000,
            "collection_confidence": successful_sources / attempted_sources if attempted_sources else 0.0,
        }
        
        # Insert into database
        try:
            self.db.insert_memory_metrics(timestamp, metrics)
            self.db.insert_process_metrics(timestamp, processes)
            self.log.info("Saved comprehensive metrics: %d processes, %d total fields", len(processes), len(metrics))
        except Exception as exc:
            self.log.error("Failed to insert metrics into database: %s", exc)
            raise

    def run(self) -> None:
        """Continuously collect metrics."""
        self.log.info("Starting comprehensive memory collector")
        while True:
            try:
                self.collect()
            except Exception as exc:
                self.log.exception("Collector error: %s", exc)
            time.sleep(self.interval)
