import os
from pathlib import Path
import yaml

DEFAULT_CONFIG = {
    "collector": {
        "interval_seconds": 1,
        "sqlite_path": "./data/memory_intelligence.db",
        "metrics": [
            "ram",
            "swap",
            "page_faults",
            "huge_pages",
            "numa",
            "buddy",
            "page_cache",
            "slab",
            "dirty",
            "oom",
            "rss",
            "vms",
            "zones",
        ],
    },
    "ebpf": {
        "enabled": False,
        "sqlite_path": "./data/memory_intelligence.db",
        "interval_seconds": 1,
    },
    "graph": {
        "snapshot_interval": 1,
        "sqlite_path": "./data/memory_intelligence.db",
    },
    "dataset": {
        "sequence_length": 4,
        "predict_horizon": 1,
        "sqlite_path": "./data/memory_intelligence.db",
    },
    "model": {
        "hidden_channels": 128,
        "num_layers": 3,
        "lr": 0.001,
        "epochs": 5,
        "batch_size": 8,
        "checkpoint_path": "./data/gnn_checkpoint.pt",
    },
    "game": {
        "sqlite_path": "./data/memory_intelligence.db",
        "swap_cost": 1.3,
        "huge_page_reward": 0.8,
        "delay_penalty": 0.4,
    },
    "ipc": {
        "zmq_pub": "ipc://./ipc/collector.sock",
        "zmq_sub": "ipc://./ipc/feature.sock",
    },
    "dashboard": {
        "port": 8501,
    },
}


def load_config(path: str = None) -> dict:
    if path is None:
        config_path = Path(__file__).resolve().parent.parent / "config" / "default.yaml"
    else:
        config_path = Path(path).resolve()
    if not config_path.exists():
        return DEFAULT_CONFIG
    with config_path.open("r", encoding="utf-8") as stream:
        loaded = yaml.safe_load(stream) or {}
    merged = DEFAULT_CONFIG.copy()
    for section, values in loaded.items():
        if section in merged and isinstance(values, dict):
            merged[section].update(values)
        else:
            merged[section] = values
    return merged
