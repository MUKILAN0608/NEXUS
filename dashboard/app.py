import sqlite3
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st

from database.schema import initialize_database
from utils.config import load_config
from utils.logger import get_logger

LOG = get_logger("dashboard")

TABLES = {
    "memory_metrics",
    "graph_snapshots",
    "predictions",
    "recommendations",
    "events",
}


def load_recent_rows(db_path: str, table: str, limit: int = 20):
    if table not in TABLES:
        raise ValueError(f"Unsupported dashboard table: {table}")

    initialize_database(db_path)
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
            (table,),
        ).fetchone()
        if not exists:
            return []
        cursor = conn.execute(f"SELECT * FROM {table} ORDER BY timestamp DESC LIMIT ?", (limit,))
        return [dict(row) for row in cursor.fetchall()]


def render_table(title: str, rows) -> None:
    st.subheader(title)
    if rows:
        st.dataframe(rows, use_container_width=True, hide_index=True)
    else:
        st.info(f"No {title.lower()} available yet.")


def load_counts(db_path: str) -> dict:
    initialize_database(db_path)
    counts = {}
    with sqlite3.connect(db_path) as conn:
        for table in sorted(TABLES | {"temporal_sequences", "process_metrics"}):
            counts[table] = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    return counts


def load_latest_prediction(db_path: str):
    rows = load_recent_rows(db_path, "predictions", limit=1)
    return rows[0] if rows else None


def linux_status_block(counts: dict, latest_prediction) -> str:
    ts = time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime())
    pred_ts = latest_prediction["timestamp"] if latest_prediction else "none"
    return "\n".join(
        [
            "graph-memory-intelctl status",
            f"time_utc            {ts}",
            f"memory_samples      {counts.get('memory_metrics', 0)}",
            f"graph_snapshots     {counts.get('graph_snapshots', 0)}",
            f"temporal_sequences  {counts.get('temporal_sequences', 0)}",
            f"predictions         {counts.get('predictions', 0)}",
            f"latest_prediction   {pred_ts}",
            "service_state        online" if counts.get("graph_snapshots", 0) else "service_state        waiting-for-snapshots",
        ]
    )


def render_prediction_bars(prediction) -> None:
    st.subheader("Prediction Gauges")
    if not prediction:
        st.warning("No predictions yet. Keep inference running; it will process graph snapshots automatically.")
        return

    labels = [
        ("Memory Pressure", "memory_pressure"),
        ("Fragmentation", "fragmentation"),
        ("Swap Usage", "swap_usage"),
        ("Huge Page Usage", "huge_page_usage"),
        ("NUMA Imbalance", "numa_imbalance"),
    ]
    for label, key in labels:
        value = max(0.0, min(1.0, float(prediction.get(key) or 0.0)))
        st.progress(value, text=f"{label}: {value:.2%}")


def main() -> None:
    config = load_config("./config/default.yaml")
    db_path = config["collector"]["sqlite_path"]
    st.set_page_config(page_title="Memory Intelligence Dashboard", layout="wide")
    st.markdown(
        """
        <style>
        .stApp { background: #0b0f10; color: #d7ffe4; }
        div[data-testid="stMetric"] {
            background: #101819;
            border: 1px solid #26433a;
            padding: 0.75rem;
        }
        code {
            color: #8fffb1 !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
    st.title("Graph Memory Intelligence")
    st.caption("Linux-style live memory graph telemetry, GNN predictions, and runtime health.")

    counts = load_counts(db_path)
    memory_rows = load_recent_rows(db_path, "memory_metrics")
    snapshot_rows = load_recent_rows(db_path, "graph_snapshots")
    prediction_rows = load_recent_rows(db_path, "predictions")
    recommendation_rows = load_recent_rows(db_path, "recommendations")
    event_rows = load_recent_rows(db_path, "events")
    latest_prediction = prediction_rows[0] if prediction_rows else None

    cols = st.columns(4)
    cols[0].metric("Memory Samples", counts["memory_metrics"])
    cols[1].metric("Graph Snapshots", counts["graph_snapshots"])
    cols[2].metric("Training Sequences", counts["temporal_sequences"])
    cols[3].metric("Predictions", counts["predictions"])

    st.code(linux_status_block(counts, latest_prediction), language="bash")
    render_prediction_bars(latest_prediction)

    render_table("Graph Snapshots", snapshot_rows)
    render_table("Memory Metrics", memory_rows)
    render_table("Predictions", prediction_rows)
    render_table("Recommendations", recommendation_rows)
    render_table("Events", event_rows)


if __name__ == "__main__":
    main()
