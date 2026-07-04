import io
import json
import platform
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

GRAPH_VERSION = "kmkg-v1"


class GraphBuilder:
    def __init__(self, config: Dict):
        self.log = get_logger(self.__class__.__name__)
        self.db = DatabaseClient(config["graph"]["sqlite_path"])
        self.interval = config["graph"]["snapshot_interval"]

    def _metric(self, memory: Dict, canonical: str, proc_key: str = None, default: float = 0.0) -> float:
        if canonical in memory and memory[canonical] is not None:
            return memory[canonical]
        if proc_key and proc_key in memory and memory[proc_key] is not None:
            return memory[proc_key]
        return default

    def _memory_ratios(self, memory: Dict) -> Dict[str, float]:
        total_ram = float(self._metric(memory, "total_ram", "MemTotal", 0) or 0)
        available_ram = float(self._metric(memory, "available_ram", "MemAvailable", 0) or 0)
        free_ram = float(self._metric(memory, "free_ram", "MemFree", 0) or 0)
        swap_total = float(self._metric(memory, "swap_total", "SwapTotal", 0) or 0)
        swap_free = float(self._metric(memory, "swap_free", "SwapFree", 0) or 0)
        huge_total = float(self._metric(memory, "huge_pages_total", "HugePages_Total", 0) or 0)
        huge_free = float(self._metric(memory, "huge_pages_free", "HugePages_Free", 0) or 0)
        memory_pressure = (total_ram - (available_ram or free_ram)) / total_ram if total_ram > 0 else 0.0
        swap_usage = (swap_total - swap_free) / swap_total if swap_total > 0 else 0.0
        huge_page_usage = (huge_total - huge_free) / huge_total if huge_total > 0 else 0.0
        return {
            "memory_pressure": max(0.0, min(1.0, memory_pressure)),
            "swap_usage": max(0.0, min(1.0, swap_usage)),
            "huge_page_usage": max(0.0, min(1.0, huge_page_usage)),
        }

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
            [
                self._metric(memory, "available_ram", "MemAvailable") / (1024**2),
                self._metric(memory, "total_ram", "MemTotal") / (1024**2),
                0,
                0,
                0,
            ],
            [
                self._metric(memory, "swap_free", "SwapFree") / (1024**2),
                self._metric(memory, "swap_total", "SwapTotal") / (1024**2),
                0,
                0,
                0,
            ],
            [
                self._metric(memory, "huge_pages_free", "HugePages_Free"),
                self._metric(memory, "huge_pages_total", "HugePages_Total"),
                0,
                0,
                0,
            ],
        ])
        return node_types, node_feats

    def _create_edges(self, processes) -> Tuple[List[int], List[int], List[int], List[float]]:
        row = []
        col = []
        edge_types = []
        edge_weights = []
        process_count = len(processes)
        ram_index = process_count
        swap_index = process_count + 1
        huge_index = process_count + 2
        for idx, process in enumerate(processes):
            row.append(idx)
            col.append(ram_index)
            edge_types.append(EDGE_TYPE_MAP["allocated"])
            edge_weights.append(max(float(process["rss"]), 1.0))
            if process["swap"] > 0:
                row.append(idx)
                col.append(swap_index)
                edge_types.append(EDGE_TYPE_MAP["swapped"])
                edge_weights.append(max(float(process["swap"]), 1.0))
            if process["rss"] > 0:
                row.append(idx)
                col.append(huge_index)
                edge_types.append(EDGE_TYPE_MAP["cached"])
                edge_weights.append(max(float(process["rss"]), 1.0))
        return row, col, edge_types, edge_weights

    def _node_records(self, node_types: List[int], node_feats: List[List[float]], processes: List[Dict]) -> List[Dict]:
        type_names = {value: key for key, value in NODE_TYPE_MAP.items()}
        records = []
        for idx, (node_type, features) in enumerate(zip(node_types, node_feats)):
            if idx < len(processes):
                name = f"process:{processes[idx].get('pid')}:{processes[idx].get('name', 'unknown')}"
            else:
                name = type_names.get(node_type, f"node_type:{node_type}")
            records.append(
                {
                    "node_id": idx,
                    "node_type": node_type,
                    "node_name": name,
                    "features": {
                        "f0": features[0],
                        "f1": features[1],
                        "f2": features[2],
                        "f3": features[3],
                        "f4": features[4],
                        "type_name": type_names.get(node_type),
                    },
                }
            )
        return records

    def _edge_records(
        self,
        rows: List[int],
        cols: List[int],
        edge_types: List[int],
        edge_weights: List[float],
    ) -> List[Dict]:
        type_names = {value: key for key, value in EDGE_TYPE_MAP.items()}
        max_weight = max(edge_weights) if edge_weights else 1.0
        records = []
        for source, target, edge_type, raw_weight in zip(rows, cols, edge_types, edge_weights):
            strength = raw_weight / max_weight if max_weight > 0 else 0.0
            records.append(
                {
                    "source_node_id": source,
                    "target_node_id": target,
                    "edge_type": edge_type,
                    "edge_name": type_names.get(edge_type, f"edge_type:{edge_type}"),
                    "weight": strength,
                    "memory_size": int(raw_weight),
                    "relationship_strength": strength,
                    "metadata": {"raw_weight_bytes": int(raw_weight)},
                }
            )
        return records

    def _metadata(self, timestamp: int, memory: Dict, processes: List[Dict], node_count: int, edge_count: int, latency: float) -> Dict:
        ratios = self._memory_ratios(memory)
        return {
            "graph_version": GRAPH_VERSION,
            "kernel_version": platform.release(),
            "timestamp": timestamp,
            "node_count": node_count,
            "edge_count": edge_count,
            "process_count": len(processes),
            "build_latency_ms": latency,
            **ratios,
        }

    def _persist_graph(self, timestamp: int, data: Data, nodes: List[Dict], edges: List[Dict], metadata: Dict) -> None:
        buffer = io.BytesIO()
        torch.save(data, buffer)
        self.db.insert_graph_snapshot(
            timestamp,
            data.num_nodes,
            data.num_edges,
            buffer.getvalue(),
            build_latency_ms=metadata["build_latency_ms"],
            graph_version=GRAPH_VERSION,
            metadata=metadata,
        )
        self.db.insert_graph_details(timestamp, nodes, edges, metadata)

    def build_snapshot_from_data(self, metrics: Dict, processes: List[Dict], timestamp: int = None) -> None:
        """Build graph snapshot from pre-fetched metrics and process data."""
        start_time = time.perf_counter()
        if timestamp is None:
            timestamp = int(time.time())
        
        self.log.info("Building graph snapshot from provided data at %s", datetime.utcfromtimestamp(timestamp).isoformat())
        
        node_types, node_feats = self._create_nodes(metrics, processes)
        row, col, edge_types, edge_weights = self._create_edges(processes)
        
        data = Data(
            x=torch.tensor(node_feats, dtype=torch.float32),
            edge_index=torch.tensor([row, col], dtype=torch.long) if row else torch.empty((2, 0), dtype=torch.long),
            edge_attr=torch.tensor(edge_types, dtype=torch.long) if edge_types else torch.empty((0,), dtype=torch.long),
            node_type=torch.tensor(node_types, dtype=torch.long),
        )
        nodes = self._node_records(node_types, node_feats, processes)
        edges = self._edge_records(row, col, edge_types, edge_weights)
        metadata = self._metadata(timestamp, metrics, processes, data.num_nodes, data.num_edges, (time.perf_counter() - start_time) * 1000)
        self._persist_graph(timestamp, data, nodes, edges, metadata)
        self.log.debug("Saved graph snapshot with %d nodes and %d edges", data.num_nodes, data.num_edges)

    def build_snapshot(self) -> None:
        start_time = time.perf_counter()
        timestamp = int(time.time())
        self.log.info("Building graph snapshot at %s", datetime.utcfromtimestamp(timestamp).isoformat())
        meminfo = SystemInspector.parse_meminfo()
        processes = SystemInspector.collect_process_memory(limit=50)
        node_types, node_feats = self._create_nodes(meminfo, processes)
        row, col, edge_types, edge_weights = self._create_edges(processes)
        data = Data(
            x=torch.tensor(node_feats, dtype=torch.float32),
            edge_index=torch.tensor([row, col], dtype=torch.long) if row else torch.empty((2, 0), dtype=torch.long),
            edge_attr=torch.tensor(edge_types, dtype=torch.long) if edge_types else torch.empty((0,), dtype=torch.long),
            node_type=torch.tensor(node_types, dtype=torch.long),
        )
        nodes = self._node_records(node_types, node_feats, processes)
        edges = self._edge_records(row, col, edge_types, edge_weights)
        metadata = self._metadata(timestamp, meminfo, processes, data.num_nodes, data.num_edges, (time.perf_counter() - start_time) * 1000)
        self._persist_graph(timestamp, data, nodes, edges, metadata)
        self.log.info("Saved graph snapshot with %d nodes and %d edges", data.num_nodes, data.num_edges)

    def run(self) -> None:
        while True:
            try:
                self.build_snapshot()
            except Exception as exc:
                self.log.exception("Graph builder error: %s", exc)
            time.sleep(self.interval)
