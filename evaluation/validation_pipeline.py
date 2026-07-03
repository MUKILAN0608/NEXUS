"""Data validation and completeness checking."""
from typing import Dict, List, Tuple

from database.access import DatabaseClient
from utils.logger import get_logger


class DataValidationPipeline:
    """Validates dataset completeness before training."""

    def __init__(self, config: Dict):
        self.log = get_logger(self.__class__.__name__)
        self.db = DatabaseClient(config["collector"]["sqlite_path"])
        self.config = config

    def check_memory_metrics(self, min_count: int = 100) -> Tuple[bool, str]:
        """Verify memory metrics exist."""
        count = self.db.count_memory_metrics()
        if count < min_count:
            return False, f"Memory metrics: {count} < {min_count}"
        return True, f"Memory metrics: {count} OK"

    def check_graph_snapshots(self, min_count: int = 50) -> Tuple[bool, str]:
        """Verify graph snapshots exist."""
        count = self.db.count_graph_snapshots()
        if count < min_count:
            return False, f"Graph snapshots: {count} < {min_count}"
        return True, f"Graph snapshots: {count} OK"

    def check_temporal_sequences(self, min_count: int = 30) -> Tuple[bool, str]:
        """Verify temporal sequences exist."""
        count = self.db.count_temporal_sequences()
        if count < min_count:
            return False, f"Temporal sequences: {count} < {min_count}"
        return True, f"Temporal sequences: {count} OK"

    def check_process_data(self) -> Tuple[bool, str]:
        """Verify process-level data exists."""
        cursor = self.db.conn.execute("SELECT COUNT(DISTINCT pid) FROM process_metrics")
        distinct_pids = cursor.fetchone()[0]
        if distinct_pids < 5:
            return False, f"Process diversity: {distinct_pids} unique PIDs < 5"
        return True, f"Process data: {distinct_pids} unique PIDs OK"

    def check_workload_variety(self) -> Tuple[bool, str]:
        """Verify multiple workload types were executed."""
        cursor = self.db.conn.execute(
            "SELECT COUNT(DISTINCT workload_name) FROM workload_events WHERE status = 'completed'"
        )
        workload_types = cursor.fetchone()[0]
        if workload_types < 3:
            return False, f"Workload variety: {workload_types} types < 3"
        return True, f"Workload types: {workload_types} OK"

    def validate_all(self) -> Tuple[bool, List[str]]:
        """Run all validation checks."""
        self.log.info("Starting data validation")
        
        checks = [
            ("Memory Metrics", self.check_memory_metrics(min_count=100)),
            ("Graph Snapshots", self.check_graph_snapshots(min_count=50)),
            ("Temporal Sequences", self.check_temporal_sequences(min_count=30)),
            ("Process Data", self.check_process_data()),
            ("Workload Variety", self.check_workload_variety()),
        ]
        
        results = []
        all_passed = True
        
        for name, (passed, message) in checks:
            status = "✅ PASS" if passed else "❌ FAIL"
            results.append(f"{status}: {message}")
            self.log.info("%s: %s", name, message)
            if not passed:
                all_passed = False
        
        return all_passed, results

    def get_dataset_stats(self) -> Dict[str, int]:
        """Get comprehensive dataset statistics."""
        return {
            "memory_metrics": self.db.count_memory_metrics(),
            "graph_snapshots": self.db.count_graph_snapshots(),
            "temporal_sequences": self.db.count_temporal_sequences(),
            "process_metrics": self.db.conn.execute("SELECT COUNT(*) FROM process_metrics").fetchone()[0],
            "ebpf_events": self.db.conn.execute("SELECT COUNT(*) FROM ebpf_events").fetchone()[0],
            "workload_events": self.db.conn.execute("SELECT COUNT(*) FROM workload_events").fetchone()[0],
        }
