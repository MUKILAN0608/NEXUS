"""Main orchestrator for automatic Linux runtime dataset generation."""
import time
from pathlib import Path
from typing import Dict

from collector.comprehensive_collector import ComprehensiveMemoryCollector
from collector.workload_generator import WorkloadGenerator
from database.access import DatabaseClient
from database.schema import initialize_database
from dataset.sequence_generator import TemporalSequenceGenerator
from evaluation.validation_pipeline import DataValidationPipeline
from graph.builder import GraphBuilder
from utils.config import load_config
from utils.logger import get_logger


class DatasetOrchestrator:
    """Orchestrates the complete pipeline for generating Linux memory datasets."""

    def __init__(self, config: Dict):
        self.log = get_logger(self.__class__.__name__)
        self.config = config
        self.db_path = config["collector"]["sqlite_path"]

    def initialize_database(self) -> None:
        """Initialize SQLite database with schema."""
        self.log.info("Initializing database at %s", self.db_path)
        initialize_database(self.db_path)
        self.log.info("Database initialized")

    def run_collection_phase(self, duration_seconds: int = 300) -> None:
        """Phase 1: Collect baseline metrics (system idle)."""
        self.log.info("=== Phase 1: Collecting Baseline Metrics (Duration: %ds) ===", duration_seconds)
        collector = ComprehensiveMemoryCollector(self.config)
        
        start_time = time.time()
        while time.time() - start_time < duration_seconds:
            try:
                collector.collect()
            except Exception as exc:
                self.log.exception("Collection error: %s", exc)
            time.sleep(self.config["collector"]["interval_seconds"])
        
        self.log.info("Baseline collection phase complete")

    def run_workload_phase(self) -> None:
        """Phase 2: Generate workloads to create diverse datasets."""
        self.log.info("=== Phase 2: Generating Workload Scenarios ===")
        
        workload_gen = WorkloadGenerator(self.config)
        collector = ComprehensiveMemoryCollector(self.config)
        
        workload_gen.run_all_workloads()
        
        # Continue collecting for cool-down period
        self.log.info("Cool-down collection phase (30 seconds)")
        start_time = time.time()
        while time.time() - start_time < 30:
            try:
                collector.collect()
            except Exception as exc:
                self.log.exception("Collection error: %s", exc)
            time.sleep(self.config["collector"]["interval_seconds"])
        
        self.log.info("Workload phase complete")

    def run_graph_building_phase(self) -> None:
        """Phase 3: Build graph snapshots from metrics."""
        self.log.info("=== Phase 3: Building Graph Snapshots ===")
        
        db = DatabaseClient(self.db_path)
        builder = GraphBuilder(self.config)
        
        # Get all metric timestamps and build graphs
        cursor = db.conn.execute(
            "SELECT DISTINCT timestamp FROM memory_metrics ORDER BY timestamp ASC"
        )
        timestamps = [row[0] for row in cursor.fetchall()]
        
        self.log.info("Building graphs for %d metric timestamps", len(timestamps))
        
        for idx, timestamp in enumerate(timestamps):
            if idx % 50 == 0:
                self.log.info("Building graph %d/%d", idx, len(timestamps))
            try:
                # Fetch metrics for this timestamp
                cursor = db.conn.execute(
                    "SELECT * FROM memory_metrics WHERE timestamp = ?",
                    (timestamp,)
                )
                metrics = dict(cursor.fetchone() or {})
                
                cursor = db.conn.execute(
                    "SELECT * FROM process_metrics WHERE timestamp = ?",
                    (timestamp,)
                )
                processes = [dict(row) for row in cursor.fetchall()]
                
                if not processes:
                    continue
                
                # Build and store graph
                builder.build_snapshot_from_data(metrics, processes, timestamp)
            except Exception as exc:
                self.log.warning("Failed to build graph for timestamp %s: %s", timestamp, exc)
        
        self.log.info("Graph building phase complete")

    def run_sequence_generation_phase(self) -> None:
        """Phase 4: Generate temporal sequences."""
        self.log.info("=== Phase 4: Generating Temporal Sequences ===")
        
        seq_gen = TemporalSequenceGenerator(self.config)
        count = seq_gen.generate_sequences(min_snapshot_count=10)
        
        self.log.info("Generated %d temporal sequences", count)

    def run_validation_phase(self) -> bool:
        """Phase 5: Validate dataset completeness."""
        self.log.info("=== Phase 5: Validating Dataset ===")
        
        validator = DataValidationPipeline(self.config)
        stats = validator.get_dataset_stats()
        
        self.log.info("Dataset Statistics:")
        for key, value in stats.items():
            self.log.info("  %s: %d", key, value)
        
        all_passed, results = validator.validate_all()
        
        for result in results:
            self.log.info("  %s", result)
        
        return all_passed

    def run_complete_pipeline(self) -> bool:
        """Run the complete dataset generation pipeline."""
        self.log.info("╔════════════════════════════════════════════════════════════════╗")
        self.log.info("║   Linux Memory Intelligence Dataset Generation Pipeline         ║")
        self.log.info("╚════════════════════════════════════════════════════════════════╝")
        
        try:
            # Phase 1: Initialize
            self.initialize_database()
            
            # Phase 2: Collect baseline
            self.run_collection_phase(duration_seconds=300)
            
            # Phase 3: Generate workloads
            self.run_workload_phase()
            
            # Phase 4: Build graphs
            self.run_graph_building_phase()
            
            # Phase 5: Generate sequences
            self.run_sequence_generation_phase()
            
            # Phase 6: Validate
            success = self.run_validation_phase()
            
            if success:
                self.log.info("╔════════════════════════════════════════════════════════════════╗")
                self.log.info("║         ✅ Dataset generation SUCCESSFUL                        ║")
                self.log.info("║         Ready for training!                                    ║")
                self.log.info("╚════════════════════════════════════════════════════════════════╝")
            else:
                self.log.warning("Dataset validation failed; more data collection needed")
            
            return success
        except Exception as exc:
            self.log.exception("Pipeline failed: %s", exc)
            return False


def main() -> None:
    config = load_config()
    orchestrator = DatasetOrchestrator(config)
    success = orchestrator.run_complete_pipeline()
    return 0 if success else 1


if __name__ == "__main__":
    main()
