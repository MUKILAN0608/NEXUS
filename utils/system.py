import os
import json
import subprocess
from pathlib import Path
from typing import Dict, List, Optional
import psutil


class SystemInspector:
    @staticmethod
    def read_proc_file(path: str) -> str:
        with open(path, "r", encoding="utf-8", errors="ignore") as handle:
            return handle.read()

    @staticmethod
    def parse_meminfo() -> Dict[str, int]:
        result = {}
        text = SystemInspector.read_proc_file("/proc/meminfo")
        for line in text.splitlines():
            if ":" not in line:
                continue
            key, value = line.split(":", 1)
            parts = value.strip().split()
            result[key] = int(parts[0])
        return result

    @staticmethod
    def parse_vmstat() -> Dict[str, int]:
        result = {}
        text = SystemInspector.read_proc_file("/proc/vmstat")
        for line in text.splitlines():
            parts = line.split()
            if len(parts) != 2:
                continue
            result[parts[0]] = int(parts[1])
        return result

    @staticmethod
    def parse_zoneinfo() -> Dict[str, Dict[str, int]]:
        zone_path = "/proc/zoneinfo"
        zones = {}
        raw = SystemInspector.read_proc_file(zone_path)
        current_zone = None
        for line in raw.splitlines():
            line = line.strip()
            if line.startswith("Node") and ":" in line:
                continue
            if line.startswith("Zone"):
                current_zone = line.split()[1]
                zones[current_zone] = {}
                continue
            if current_zone is None or ":" not in line:
                continue
            key, value = line.split(":", 1)
            zones[current_zone][key.strip()] = int(value.strip().split()[0])
        return zones

    @staticmethod
    def parse_slabinfo() -> Dict[str, int]:
        result = {}
        try:
            raw = SystemInspector.read_proc_file("/proc/slabinfo")
        except (FileNotFoundError, PermissionError, OSError):
            return result
        for line in raw.splitlines()[2:]:
            cells = line.split()
            if len(cells) < 5:
                continue
            slab_name = cells[0]
            active_objs = int(cells[2])
            result[slab_name] = active_objs
        return result

    @staticmethod
    def collect_process_memory(limit: int = 50) -> List[Dict[str, object]]:
        processes = []
        for proc in psutil.process_iter(["pid", "name", "memory_info", "num_threads"]):
            try:
                info = proc.info
                mem = info["memory_info"]
                processes.append(
                    {
                        "pid": info["pid"],
                        "name": info.get("name") or "unknown",
                        "rss": mem.rss,
                        "vms": mem.vms,
                        "shared": getattr(mem, "shared", 0),
                        "swap": getattr(mem, "swap", 0),
                        "num_threads": info.get("num_threads", 0),
                    }
                )
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        processes.sort(key=lambda item: item["rss"], reverse=True)
        return processes[:limit]

    @staticmethod
    def command_output(command: List[str]) -> str:
        return subprocess.check_output(command, text=True, stderr=subprocess.DEVNULL)

    @staticmethod
    def parse_numastat() -> Dict[str, int]:
        path = "/proc/zoneinfo"
        if not Path(path).exists():
            return {}
        raw = SystemInspector.read_proc_file(path)
        result = {}
        for line in raw.splitlines():
            if "numa_hit" in line or "numa_miss" in line or "numa_foreign" in line:
                stripped = line.strip()
                if ":" in stripped:
                    key, value = stripped.split(":", 1)
                    result[key.strip()] = int(value.strip().split()[0])
                else:
                    parts = stripped.split()
                    if len(parts) >= 2 and parts[-1].isdigit():
                        result[parts[0]] = int(parts[-1])
        return result
