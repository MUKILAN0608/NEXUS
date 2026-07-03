import io
import json
import time
from datetime import datetime
from typing import Dict, List, Tuple

import torch
from torch_geometric.data import Data
from database.access import DatabaseClient
from utils.logger import get_logger
from utils.system import SystemInspector

NODE_TYPE_MAP = {
    "process": 0,
    "memory_region": 1,
    "ram_block": 2,
    "swap": 3,
    "huge_page": 4,
    "numa_node": 5,
    "cpu": 6,
    "page_cache": 7,
    "memory_zone": 8,
}

EDGE_TYPE_MAP = {
    "allocated": 0,
    "mapped": 1,
    "shared": 2,
    "swapped": 3,
    "cached": 4,
    "migrated": 5,
    "adjacent": 6,
    "numa_locality": 7,
}


class GraphBuilder:
    def __init__(self, config: Dict):
        self.log = get_logger(self.__class__.__name__)
        self.db = DatabaseClient(config["graph"]["sqlite_path"])
        self.interval = config["graph"]["snapshot_interval"]

    def _create_nodes(self, memory, processes) -> Tuple[List[int], List[List[float]]]:
        node_types = []
        node_feats = []
        # Process nodes
        for process in processes:
            node_types.append(NODE_TYPE_MAP["process"])
            node_feats.append([
                process["rss"] / (1024**3),
                process["vms"] / (1024**3),
                process["shared"] / (1024**3),
                process["swap"] / (1024**3),
                process["num_threads"],
            ])
        # Root nodes for RAM, swap, huge page, numa
        node_types.extend([
            NODE_TYPE_MAP["ram_block"],
            NODE_TYPE_MAP["swap"],
            NODE_TYPE_MAP["huge_page"],
        ])
        node_feats.extend([
            [memory.get("MemAvailable", 0) / (1024**3), memory.get("MemTotal", 0) / (1024**3), 0, 0, 0],
            [memory.get("SwapFree", 0) / (1024**3), memory.get("SwapTotal", 0) / (1024**3), 0, 0, 0],
            [memory.get("HugePages_Free", 0), memory.get("HugePages_Total", 0), 0, 0, 0],
        ])
        return node_types, node_feats

    def _create_edges(self, processes) -> Tuple[List[int], List[int], List[int]]:
        row = []
        col = []
        edge_types = []
        process_count = len(processes)
        ram_index = process_count
        swap_index = process_count + 1
        huge_index = process_count + 2
        for idx, process in enumerate(processes):
            row.append(idx)
            col.append(ram_index)
            edge_types.append(EDGE_TYPE_MAP["allocated"])
            if process["swap"] > 0:
                row.append(idx)
                col.append(swap_index)
                edge_types.append(EDGE_TYPE_MAP["swapped"])
            if process["rss"] > 0:
                row.append(idx)
                col.append(huge_index)
                edge_types.append(EDGE_TYPE_MAP["cached"])
        return row, col, edge_types

    def build_snapshot_from_data(self, metrics: Dict, processes: List[Dict], timestamp: int = None) -> None:
        """Build graph snapshot from pre-fetched metrics and process data."""
        if timestamp is None:
            timestamp = int(time.time())
        
        self.log.info("Building graph snapshot from provided data at %s", datetime.utcfromtimestamp(timestamp).isoformat())
        
        node_types, node_feats = self._create_nodes(metrics, processes)
        row, col, edge_types = self._create_edges(processes)
        
        data = Data(
            x=torch.tensor(node_feats, dtype=torch.float32),
            edge_index=torch.tensor([row, col], dtype=torch.long) if row else torch.empty((2, 0), dtype=torch.long),
            edge_attr=torch.tensor(edge_types, dtype=torch.long) if edge_types else torch.empty((0,), dtype=torch.long),
            node_type=torch.tensor(node_types, dtype=torch.long),
        )
        
        buffer = io.BytesIO()
        torch.save(data, buffer)
        blob = buffer.getvalue()
        self.db.insert_graph_snapshot(timestamp, data.num_nodes, data.num_edges, blob)
        self.log.debug("Saved graph snapshot with %d nodes and %d edges", data.num_nodes, data.num_edges)

    def build_snapshot(self) -> None:
        timestamp = int(time.time())
        self.log.info("Building graph snapshot at %s", datetime.utcfromtimestamp(timestamp).isoformat())
        meminfo = SystemInspector.parse_meminfo()
        processes = SystemInspector.collect_process_memory(limit=50)
        node_types, node_feats = self._create_nodes(meminfo, processes)
        row, col, edge_types = self._create_edges(processes)
        data = Data(
            x=torch.tensor(node_feats, dtype=torch.float32),
            edge_index=torch.tensor([row, col], dtype=torch.long) if row else torch.empty((2, 0), dtype=torch.long),
            edge_attr=torch.tensor(edge_types, dtype=torch.long) if edge_types else torch.empty((0,), dtype=torch.long),
            node_type=torch.tensor(node_types, dtype=torch.long),
        )
        buffer = io.BytesIO()
        torch.save(data, buffer)
        blob = buffer.getvalue()
        self.db.insert_graph_snapshot(timestamp, data.num_nodes, data.num_edges, blob)
        self.log.info("Saved graph snapshot with %d nodes and %d edges", data.num_nodes, data.num_edges)

    def run(self) -> None:
        while True:
            try:
                self.build_snapshot()
            except Exception as exc:
                self.log.exception("Graph builder error: %s", exc)
            time.sleep(self.interval)
