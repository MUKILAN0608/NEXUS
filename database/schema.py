import sqlite3
from pathlib import Path
from typing import Optional

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS memory_metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp INTEGER NOT NULL UNIQUE,
    total_ram INTEGER,
    free_ram INTEGER,
    available_ram INTEGER,
    buffers INTEGER,
    cached INTEGER,
    swap_total INTEGER,
    swap_free INTEGER,
    page_faults INTEGER,
    major_faults INTEGER,
    minor_faults INTEGER,
    page_reclaims INTEGER,
    compaction_events INTEGER,
    huge_pages_total INTEGER,
    huge_pages_free INTEGER,
    huge_pages_used INTEGER,
    dirty INTEGER,
    active INTEGER,
    inactive INTEGER,
    numa_stats TEXT,
    buddy_stats TEXT,
    slab_stats TEXT,
    zone_stats TEXT,
    pagetypeinfo TEXT,
    collection_latency_ms REAL,
    collection_confidence REAL
);

CREATE TABLE IF NOT EXISTS process_metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp INTEGER NOT NULL,
    pid INTEGER,
    name TEXT,
    rss INTEGER,
    vms INTEGER,
    shared INTEGER,
    swap INTEGER,
    num_threads INTEGER,
    major_faults INTEGER,
    minor_faults INTEGER,
    cpu_percent REAL,
    mem_percent REAL,
    FOREIGN KEY (timestamp) REFERENCES memory_metrics(timestamp)
);

CREATE TABLE IF NOT EXISTS graph_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp INTEGER NOT NULL UNIQUE,
    node_count INTEGER,
    edge_count INTEGER,
    data BLOB NOT NULL,
    build_latency_ms REAL,
    graph_version TEXT,
    metadata TEXT,
    FOREIGN KEY (timestamp) REFERENCES memory_metrics(timestamp)
);

CREATE TABLE IF NOT EXISTS graph_nodes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    graph_timestamp INTEGER NOT NULL,
    node_id INTEGER,
    node_type INTEGER,
    node_name TEXT,
    features TEXT,
    FOREIGN KEY (graph_timestamp) REFERENCES graph_snapshots(timestamp)
);

CREATE TABLE IF NOT EXISTS graph_edges (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    graph_timestamp INTEGER NOT NULL,
    source_node_id INTEGER,
    target_node_id INTEGER,
    edge_type INTEGER,
    edge_name TEXT,
    weight REAL,
    memory_size INTEGER,
    relationship_strength REAL,
    metadata TEXT,
    FOREIGN KEY (graph_timestamp) REFERENCES graph_snapshots(timestamp)
);

CREATE TABLE IF NOT EXISTS graph_metadata (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    graph_timestamp INTEGER NOT NULL UNIQUE,
    graph_version TEXT,
    kernel_version TEXT,
    node_count INTEGER,
    edge_count INTEGER,
    process_count INTEGER,
    memory_pressure REAL,
    swap_usage REAL,
    huge_page_usage REAL,
    build_latency_ms REAL,
    metadata TEXT,
    FOREIGN KEY (graph_timestamp) REFERENCES graph_snapshots(timestamp)
);

CREATE TABLE IF NOT EXISTS ebpf_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp INTEGER NOT NULL,
    event_type TEXT,
    pid INTEGER,
    cpu INTEGER,
    address INTEGER,
    size INTEGER,
    pages INTEGER,
    comm TEXT,
    metadata TEXT,
    FOREIGN KEY (timestamp) REFERENCES memory_metrics(timestamp)
);

CREATE TABLE IF NOT EXISTS temporal_sequences (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sequence_id INTEGER NOT NULL,
    start_timestamp INTEGER NOT NULL,
    end_timestamp INTEGER NOT NULL,
    target_timestamp INTEGER NOT NULL,
    history_length INTEGER,
    graph_count INTEGER,
    memory_pressure REAL,
    fragmentation REAL,
    swap_usage REAL,
    huge_page_usage REAL,
    numa_imbalance REAL,
    FOREIGN KEY (start_timestamp) REFERENCES graph_snapshots(timestamp),
    FOREIGN KEY (target_timestamp) REFERENCES graph_snapshots(timestamp)
);

CREATE TABLE IF NOT EXISTS workload_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp INTEGER NOT NULL,
    workload_name TEXT,
    workload_type TEXT,
    duration_seconds INTEGER,
    status TEXT,
    metadata TEXT
);

CREATE TABLE IF NOT EXISTS training_metadata (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    key TEXT UNIQUE,
    value TEXT,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS predictions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp INTEGER NOT NULL,
    memory_pressure REAL,
    fragmentation REAL,
    swap_usage REAL,
    huge_page_usage REAL,
    numa_imbalance REAL,
    memory_trend REAL,
    future_memory_health REAL,
    confidence REAL,
    uncertainty REAL,
    inference_latency_ms REAL,
    model_version TEXT
);

CREATE TABLE IF NOT EXISTS recommendations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp INTEGER NOT NULL,
    process_pid INTEGER,
    action TEXT,
    utility REAL,
    reason TEXT,
    confidence REAL,
    expected_gain REAL,
    risk_level TEXT,
    metadata TEXT
);

CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp INTEGER NOT NULL,
    event_type TEXT,
    description TEXT,
    severity TEXT,
    confidence REAL,
    recommendation TEXT,
    related_processes TEXT,
    metadata TEXT
);

CREATE INDEX IF NOT EXISTS idx_memory_metrics_timestamp ON memory_metrics(timestamp);
CREATE INDEX IF NOT EXISTS idx_process_metrics_timestamp ON process_metrics(timestamp);
CREATE INDEX IF NOT EXISTS idx_graph_snapshots_timestamp ON graph_snapshots(timestamp);
CREATE INDEX IF NOT EXISTS idx_graph_nodes_timestamp ON graph_nodes(graph_timestamp);
CREATE INDEX IF NOT EXISTS idx_graph_edges_timestamp ON graph_edges(graph_timestamp);
CREATE INDEX IF NOT EXISTS idx_graph_metadata_timestamp ON graph_metadata(graph_timestamp);
CREATE INDEX IF NOT EXISTS idx_ebpf_events_timestamp ON ebpf_events(timestamp);
CREATE INDEX IF NOT EXISTS idx_temporal_sequences_start ON temporal_sequences(start_timestamp);
CREATE UNIQUE INDEX IF NOT EXISTS idx_temporal_sequences_window ON temporal_sequences(start_timestamp, target_timestamp);
CREATE INDEX IF NOT EXISTS idx_predictions_timestamp ON predictions(timestamp);
CREATE UNIQUE INDEX IF NOT EXISTS idx_predictions_unique_timestamp ON predictions(timestamp);
CREATE INDEX IF NOT EXISTS idx_recommendations_timestamp ON recommendations(timestamp);
CREATE INDEX IF NOT EXISTS idx_events_timestamp ON events(timestamp);
"""

MIGRATIONS = {
    "memory_metrics": {
        "collection_latency_ms": "REAL",
        "collection_confidence": "REAL",
    },
    "graph_snapshots": {
        "build_latency_ms": "REAL",
        "graph_version": "TEXT",
        "metadata": "TEXT",
    },
    "graph_edges": {
        "edge_name": "TEXT",
        "memory_size": "INTEGER",
        "relationship_strength": "REAL",
        "metadata": "TEXT",
    },
    "predictions": {
        "memory_trend": "REAL",
        "future_memory_health": "REAL",
        "confidence": "REAL",
        "uncertainty": "REAL",
        "inference_latency_ms": "REAL",
        "model_version": "TEXT",
    },
    "recommendations": {
        "confidence": "REAL",
        "expected_gain": "REAL",
        "risk_level": "TEXT",
        "metadata": "TEXT",
    },
    "events": {
        "severity": "TEXT",
        "confidence": "REAL",
        "recommendation": "TEXT",
        "related_processes": "TEXT",
    },
}


def _column_names(conn: sqlite3.Connection, table: str) -> set[str]:
    return {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}


def _apply_migrations(conn: sqlite3.Connection) -> None:
    for table, columns in MIGRATIONS.items():
        existing = _column_names(conn, table)
        for column, column_type in columns.items():
            if column not in existing:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {column_type}")


def initialize_database(path: str) -> None:
    db_path = Path(path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.executescript(SCHEMA_SQL)
        _apply_migrations(conn)
        conn.commit()
