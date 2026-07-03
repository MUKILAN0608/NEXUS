import tempfile
from database.schema import initialize_database
from database.access import DatabaseClient


def test_initialize_database():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = f"{tmpdir}/test.db"
        initialize_database(db_path)
        assert _Path(db_path).exists()


def test_initialize_database_creates_runtime_tables():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = f"{tmpdir}/test.db"
        initialize_database(db_path)
        client = DatabaseClient(db_path)
        expected_tables = {
            "memory_metrics",
            "graph_snapshots",
            "temporal_sequences",
            "predictions",
            "recommendations",
            "events",
        }
        rows = client.conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        ).fetchall()
        client.close()
        assert expected_tables.issubset({row[0] for row in rows})


def test_insert_memory_metrics():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = f"{tmpdir}/test.db"
        initialize_database(db_path)
        client = DatabaseClient(db_path)
        client.insert_memory_metrics(12345, {"MemTotal": 1000000, "MemFree": 500000})
        rows = client.query_recent_metrics(limit=1)
        assert len(rows) == 1
        client.close()


try:
    from pathlib import Path as _Path
except ImportError:
    _Path = None
