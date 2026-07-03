-- SQLite schema for Graph Neural Network Memory Intelligence

CREATE TABLE IF NOT EXISTS memory_metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp INTEGER NOT NULL,
    total_ram INTEGER,
    free_ram INTEGER,
    available_ram INTEGER,
    buffers INTEGER,
    cached INTEGER,
    swap_total INTEGER,
    swap_free INTEGER,
    page_faults INTEGER,
    huge_pages_total INTEGER,
    huge_pages_free INTEGER,
    dirty INTEGER,
    active INTEGER,
    inactive INTEGER,
    numa_stats TEXT,
    buddy_stats TEXT,
    slab_stats TEXT,
    zone_stats TEXT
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
    num_threads INTEGER
);

CREATE TABLE IF NOT EXISTS graph_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp INTEGER NOT NULL,
    node_count INTEGER,
    edge_count INTEGER,
    data BLOB NOT NULL
);

CREATE TABLE IF NOT EXISTS predictions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp INTEGER NOT NULL,
    memory_pressure REAL,
    fragmentation REAL,
    swap_usage REAL,
    huge_page_usage REAL,
    numa_imbalance REAL
);

CREATE TABLE IF NOT EXISTS recommendations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp INTEGER NOT NULL,
    process_pid INTEGER,
    action TEXT,
    utility REAL,
    reason TEXT
);

CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp INTEGER NOT NULL,
    event_type TEXT,
    description TEXT,
    metadata TEXT
);
