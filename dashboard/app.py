import html
import platform
import sqlite3
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import altair as alt
import pandas as pd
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
    "graph_metadata",
    "process_metrics",
}

ORDER_COLUMNS = {
    "graph_metadata": "graph_timestamp",
}

CHART_COLORS = [
    "#36d399",
    "#38bdf8",
    "#f59e0b",
    "#f43f5e",
    "#a78bfa",
    "#e5e7eb",
]


def clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, float(value or 0.0)))


def kib_to_gib(value: float) -> float:
    return float(value or 0.0) / 1024 / 1024


def bytes_to_mib(value: float) -> float:
    return float(value or 0.0) / 1024 / 1024


def compact_int(value: int | float | None) -> str:
    value = int(value or 0)
    if value >= 1_000_000:
        return f"{value / 1_000_000:.2f}M"
    if value >= 1_000:
        return f"{value / 1_000:.1f}K"
    return str(value)


def pct(value: float | None) -> str:
    return f"{clamp(value) * 100:.1f}%"


def safe_text(value: object) -> str:
    return html.escape(str(value if value is not None else "none"))


def timestamp_text(value: object) -> str:
    try:
        return time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime(int(value)))
    except (TypeError, ValueError):
        return "not available"


def row_age_seconds(row: dict | None, column: str = "timestamp") -> int | None:
    if not row or row.get(column) is None:
        return None
    try:
        return max(0, int(time.time()) - int(row[column]))
    except (TypeError, ValueError):
        return None


def age_text(age_seconds: int | None) -> str:
    if age_seconds is None:
        return "no data"
    if age_seconds < 60:
        return f"{age_seconds}s ago"
    if age_seconds < 3600:
        return f"{age_seconds // 60}m ago"
    return f"{age_seconds // 3600}h {(age_seconds % 3600) // 60}m ago"


def freshness_state(age_seconds: int | None) -> str:
    if age_seconds is None:
        return "bad"
    if age_seconds <= 15:
        return "good"
    if age_seconds <= 120:
        return "watch"
    return "bad"


def freshness_label(age_seconds: int | None) -> str:
    if age_seconds is None:
        return "missing"
    if age_seconds <= 15:
        return "live"
    if age_seconds <= 120:
        return "lagging"
    return "stale"


def load_recent_rows(db_path: str, table: str, limit: int = 100) -> list[dict]:
    if table not in TABLES:
        raise ValueError(f"Unsupported dashboard table: {table}")

    initialize_database(db_path)
    order_column = ORDER_COLUMNS.get(table, "timestamp")
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
            (table,),
        ).fetchone()
        if not exists:
            return []
        rows = conn.execute(
            f"SELECT * FROM {table} ORDER BY {order_column} DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(row) for row in rows]


def load_counts(db_path: str) -> dict:
    initialize_database(db_path)
    counts = {}
    with sqlite3.connect(db_path) as conn:
        for table in sorted(TABLES | {"temporal_sequences"}):
            counts[table] = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    return counts


def load_top_processes(db_path: str, limit: int = 10) -> list[dict]:
    initialize_database(db_path)
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        timestamp_row = conn.execute("SELECT MAX(timestamp) FROM process_metrics").fetchone()
        timestamp = timestamp_row[0] if timestamp_row else None
        if timestamp is None:
            return []
        rows = conn.execute(
            """
            SELECT timestamp, pid, name, rss, vms, shared, swap, num_threads, cpu_percent, mem_percent
            FROM process_metrics
            WHERE timestamp = ?
            ORDER BY rss DESC
            LIMIT ?
            """,
            (timestamp, limit),
        ).fetchall()
        return [dict(row) for row in rows]


def frame(rows: list[dict]) -> pd.DataFrame:
    return pd.DataFrame(rows)


def with_datetime(df: pd.DataFrame, column: str = "timestamp") -> pd.DataFrame:
    if df.empty or column not in df:
        return df
    df = df.copy()
    df["time"] = pd.to_datetime(df[column], unit="s", errors="coerce")
    return df.sort_values("time")


def numeric_column(df: pd.DataFrame, column: str, default: float = 0.0) -> pd.Series:
    if column not in df:
        return pd.Series([default] * len(df), index=df.index, dtype="float64")
    return pd.to_numeric(df[column], errors="coerce").fillna(default).astype("float64")


def health_score(prediction: dict | None) -> float:
    if not prediction:
        return 0.0
    stress = max(
        clamp(prediction.get("memory_pressure")),
        clamp(prediction.get("fragmentation")),
        clamp(prediction.get("swap_usage")),
        clamp(prediction.get("numa_imbalance")),
    )
    return max(0.0, min(100.0, (1.0 - stress) * 100.0))


def risk_label(score: float) -> str:
    if score >= 80:
        return "Healthy"
    if score >= 60:
        return "Watch"
    if score >= 35:
        return "Degraded"
    return "Critical"


def risk_class(score: float) -> str:
    if score >= 80:
        return "good"
    if score >= 60:
        return "watch"
    if score >= 35:
        return "warn"
    return "bad"


def section_title(title: str, subtitle: str = "") -> None:
    st.markdown(
        f"""
        <div class="section-heading">
          <div class="section-title">{safe_text(title)}</div>
          <div class="section-subtitle">{safe_text(subtitle)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def metric_card(title: str, value: str, detail: str = "", state: str = "neutral") -> None:
    st.markdown(
        f"""
        <div class="metric-card {state}">
          <div class="metric-label">{safe_text(title)}</div>
          <div class="metric-value">{safe_text(value)}</div>
          <div class="metric-detail">{safe_text(detail)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def status_pill(label: str, state: str = "neutral") -> str:
    return f'<span class="pill {state}">{safe_text(label)}</span>'


def chart_panel(title: str, subtitle: str = ""):
    section_title(title, subtitle)


def render_alt_line_chart(title: str, df: pd.DataFrame, y_columns: list[str], height: int = 260) -> None:
    chart_panel(title)
    if df.empty or "time" not in df:
        st.info(f"No {title.lower()} data available yet.")
        return

    available = [column for column in y_columns if column in df]
    if not available:
        st.info(f"No chartable columns available for {title.lower()}.")
        return

    chart_df = df[["time", *available]].copy()
    for column in available:
        chart_df[column] = numeric_column(chart_df, column)
    chart_df = chart_df.dropna(subset=["time"])
    if chart_df.empty:
        st.info(f"No valid timestamped data available for {title.lower()}.")
        return

    melted = chart_df.melt("time", var_name="metric", value_name="value")
    chart = (
        alt.Chart(melted)
        .mark_line(interpolate="monotone", strokeWidth=2.4)
        .encode(
            x=alt.X("time:T", title=None),
            y=alt.Y("value:Q", title=None),
            color=alt.Color("metric:N", scale=alt.Scale(range=CHART_COLORS), legend=alt.Legend(orient="bottom")),
            tooltip=[
                alt.Tooltip("time:T", title="time"),
                alt.Tooltip("metric:N", title="metric"),
                alt.Tooltip("value:Q", title="value", format=".4f"),
            ],
        )
        .properties(height=height)
    )
    st.altair_chart(chart, width="stretch")


def render_alt_bar_chart(title: str, df: pd.DataFrame, x_column: str, y_column: str, height: int = 240) -> None:
    chart_panel(title)
    if df.empty or x_column not in df or y_column not in df:
        st.info(f"No {title.lower()} data available yet.")
        return

    chart_df = df[[x_column, y_column]].copy()
    chart_df[y_column] = numeric_column(chart_df, y_column)
    chart = (
        alt.Chart(chart_df)
        .mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3)
        .encode(
            x=alt.X(f"{x_column}:N", title=None, sort="-y", axis=alt.Axis(labelAngle=-30)),
            y=alt.Y(f"{y_column}:Q", title=None),
            color=alt.Color(f"{y_column}:Q", scale=alt.Scale(range=["#1f2937", "#36d399"]), legend=None),
            tooltip=[x_column, alt.Tooltip(f"{y_column}:Q", format=".2f")],
        )
        .properties(height=height)
    )
    st.altair_chart(chart, width="stretch")


def render_table(title: str, rows: list[dict], height: int = 300) -> None:
    section_title(title)
    if rows:
        st.dataframe(frame(rows), width="stretch", hide_index=True, height=height)
    else:
        st.info(f"No {title.lower()} available yet.")


def render_header(counts: dict, prediction: dict | None, score: float, db_path: str, ages: dict[str, int | None]) -> None:
    latest_prediction = timestamp_text(prediction.get("timestamp")) if prediction else "not available"
    collector_state = freshness_state(ages.get("collector"))
    graph_state = freshness_state(ages.get("graph"))
    inference_state = freshness_state(ages.get("inference"))
    st.markdown(
        f"""
        <div class="compact-title">
          <div class="eyebrow">Graph Memory Intelligence</div>
          <div class="app-title">Linux Memory Intelligence Dashboard</div>
          <div class="app-subtitle">
            Professional runtime view for memory telemetry, graph state, predictions, alerts, and recommendations.
          </div>
        </div>
        <div class="command-strip">
          <span>kernel {safe_text(platform.release())}</span>
          <span>db {safe_text(db_path)}</span>
          <span>latest_prediction {safe_text(latest_prediction)}</span>
          <span>samples {compact_int(counts.get("memory_metrics", 0))}</span>
          <span>collector {freshness_label(ages.get("collector"))} {age_text(ages.get("collector"))}</span>
          <span>graph {freshness_label(ages.get("graph"))} {age_text(ages.get("graph"))}</span>
          <span>inference {freshness_label(ages.get("inference"))} {age_text(ages.get("inference"))}</span>
          {status_pill("collector " + freshness_label(ages.get("collector")), collector_state)}
          {status_pill("graph " + freshness_label(ages.get("graph")), graph_state)}
          {status_pill("inference " + freshness_label(ages.get("inference")), inference_state)}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpis(counts: dict, prediction: dict | None, latest_metric: dict, score: float, ages: dict[str, int | None]) -> None:
    total = latest_metric.get("total_ram") or 0
    available = latest_metric.get("available_ram") if latest_metric.get("available_ram") is not None else latest_metric.get("free_ram")
    ram_used = max(0, total - (available or 0))
    ram_ratio = ram_used / total if total else 0.0
    confidence = clamp(prediction.get("confidence")) if prediction else 0.0

    cols = st.columns(6)
    with cols[0]:
        health_detail = "latest prediction" if freshness_state(ages.get("inference")) != "bad" else f"stale output, {age_text(ages.get('inference'))}"
        metric_card("Health", f"{score:.0f}", health_detail, risk_class(score) if freshness_state(ages.get("inference")) != "bad" else "bad")
    with cols[1]:
        metric_card("RAM Used", pct(ram_ratio), f"{kib_to_gib(ram_used):.2f} of {kib_to_gib(total):.2f} GiB", "neutral")
    with cols[2]:
        metric_card("Confidence", pct(confidence), "latest model confidence", "good" if confidence >= 0.7 else "watch")
    with cols[3]:
        metric_card("Graphs", compact_int(counts.get("graph_snapshots", 0)), f"last {age_text(ages.get('graph'))}", freshness_state(ages.get("graph")))
    with cols[4]:
        metric_card("Predictions", compact_int(counts.get("predictions", 0)), f"last {age_text(ages.get('inference'))}", freshness_state(ages.get("inference")))
    with cols[5]:
        metric_card("Alerts", compact_int(counts.get("events", 0)), "event records", "warn" if counts.get("events", 0) else "good")


def render_status_block(counts: dict, prediction: dict | None) -> None:
    pred_ts = prediction["timestamp"] if prediction else "none"
    lines = [
        "graph-memory-intelctl status",
        f"time_utc            {time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime())}",
        f"kernel_release      {platform.release()}",
        f"memory_samples      {counts.get('memory_metrics', 0)}",
        f"graph_snapshots     {counts.get('graph_snapshots', 0)}",
        f"temporal_sequences  {counts.get('temporal_sequences', 0)}",
        f"predictions         {counts.get('predictions', 0)}",
        f"recommendations     {counts.get('recommendations', 0)}",
        f"kernel_events       {counts.get('events', 0)}",
        f"latest_prediction   {pred_ts}",
        "dashboard_refresh    manual",
    ]
    st.code("\n".join(lines), language="bash")


def render_prediction_summary(prediction: dict | None) -> None:
    section_title("Prediction State", "Latest model outputs normalized from 0.0 to 1.0")
    if not prediction:
        st.info("No predictions available yet.")
        return

    groups = [
        ("Memory Pressure", "memory_pressure", "bad"),
        ("Fragmentation", "fragmentation", "warn"),
        ("Swap Usage", "swap_usage", "watch"),
        ("Huge Pages", "huge_page_usage", "neutral"),
        ("NUMA Imbalance", "numa_imbalance", "warn"),
    ]
    for label, key, state in groups:
        value = clamp(prediction.get(key))
        st.markdown(
            f"""
            <div class="progress-row">
              <div class="progress-name">{safe_text(label)}</div>
              <div class="progress-shell"><div class="progress-fill {state}" style="width:{value * 100:.1f}%"></div></div>
              <div class="progress-value">{value:.1%}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_memory_overview(metric: dict) -> None:
    section_title("Kernel Memory State", "Current RAM, swap, page cache, dirty, and active memory")
    if not metric:
        st.info("No memory metrics available yet.")
        return

    total = metric.get("total_ram") or 0
    available = metric.get("available_ram") if metric.get("available_ram") is not None else metric.get("free_ram")
    swap_total = metric.get("swap_total") or 0
    swap_free = metric.get("swap_free") or 0
    used = max(0, total - (available or 0))
    swap_used = max(0, swap_total - swap_free)
    cached = metric.get("cached") or 0
    dirty = metric.get("dirty") or 0

    cols = st.columns(4)
    with cols[0]:
        metric_card("RAM Used", f"{kib_to_gib(used):.2f} GiB", f"total {kib_to_gib(total):.2f} GiB", "neutral")
    with cols[1]:
        metric_card("Available", f"{kib_to_gib(available):.2f} GiB", "kernel available memory", "good")
    with cols[2]:
        metric_card("Swap Used", f"{kib_to_gib(swap_used):.2f} GiB", f"total {kib_to_gib(swap_total):.2f} GiB", "watch" if swap_used else "good")
    with cols[3]:
        metric_card("Dirty Pages", f"{kib_to_gib(dirty):.3f} GiB", f"cache {kib_to_gib(cached):.2f} GiB", "warn" if dirty else "neutral")


def render_memory_chart(memory_rows: list[dict]) -> None:
    df = with_datetime(frame(memory_rows))
    if df.empty:
        section_title("Memory Timeline")
        st.info("No memory timeline available yet.")
        return

    total = numeric_column(df, "total_ram")
    available = numeric_column(df, "available_ram")
    free = numeric_column(df, "free_ram")
    available = available.where(available > 0, free)
    swap_total = numeric_column(df, "swap_total")
    swap_free = numeric_column(df, "swap_free")
    cached = numeric_column(df, "cached")
    dirty = numeric_column(df, "dirty")
    active = numeric_column(df, "active")
    inactive = numeric_column(df, "inactive")

    df["memory_pressure"] = ((total - available) / total.where(total > 0)).fillna(0).clip(0, 1)
    df["swap_usage"] = ((swap_total - swap_free) / swap_total.where(swap_total > 0)).fillna(0).clip(0, 1)
    df["cache_gib"] = cached / 1024 / 1024
    df["dirty_gib"] = dirty / 1024 / 1024
    df["active_gib"] = active / 1024 / 1024
    df["inactive_gib"] = inactive / 1024 / 1024

    render_alt_line_chart("Memory Pressure and Swap", df, ["memory_pressure", "swap_usage"], height=290)
    a, b = st.columns(2)
    with a:
        render_alt_line_chart("Cache and Dirty Memory", df, ["cache_gib", "dirty_gib"], height=230)
    with b:
        render_alt_line_chart("Active and Inactive Memory", df, ["active_gib", "inactive_gib"], height=230)


def render_prediction_chart(prediction_rows: list[dict]) -> None:
    df = with_datetime(frame(prediction_rows))
    if df.empty:
        section_title("Prediction Timeline")
        st.info("No prediction timeline available yet.")
        return

    prediction_columns = [
        "memory_pressure",
        "fragmentation",
        "swap_usage",
        "huge_page_usage",
        "numa_imbalance",
    ]
    for column in prediction_columns:
        if column in df:
            df[column] = numeric_column(df, column).clip(0, 1)
    render_alt_line_chart("Prediction Timeline", df, prediction_columns, height=310)

    health_columns = ["confidence", "uncertainty", "future_memory_health", "inference_latency_ms"]
    for column in health_columns:
        if column in df:
            df[column] = numeric_column(df, column)
    render_alt_line_chart("Inference Quality", df, health_columns, height=235)


def render_graph_chart(snapshot_rows: list[dict], metadata_rows: list[dict]) -> None:
    snapshot_df = with_datetime(frame(snapshot_rows))
    if not snapshot_df.empty:
        for column in ["node_count", "edge_count", "build_latency_ms"]:
            if column in snapshot_df:
                snapshot_df[column] = numeric_column(snapshot_df, column)
        render_alt_line_chart("Graph Growth", snapshot_df, ["node_count", "edge_count"], height=270)
        render_alt_line_chart("Graph Build Latency", snapshot_df, ["build_latency_ms"], height=220)
    else:
        section_title("Graph Growth")
        st.info("No graph snapshot data available yet.")

    metadata_df = frame(metadata_rows)
    if not metadata_df.empty:
        if "graph_timestamp" in metadata_df:
            metadata_df["time"] = pd.to_datetime(metadata_df["graph_timestamp"], unit="s", errors="coerce")
            metadata_df = metadata_df.sort_values("time")
        for column in ["memory_pressure", "swap_usage", "huge_page_usage"]:
            if column in metadata_df:
                metadata_df[column] = numeric_column(metadata_df, column).clip(0, 1)
        render_alt_line_chart("Graph-Derived Memory State", metadata_df, ["memory_pressure", "swap_usage", "huge_page_usage"], height=235)


def render_process_chart(process_rows: list[dict]) -> None:
    df = frame(process_rows)
    if df.empty:
        section_title("Top Memory Consumers")
        st.info("No process metrics available yet.")
        return

    df = df.copy()
    df["name"] = df["name"].fillna("unknown")
    df["process"] = df["pid"].astype(str) + " " + df["name"]
    df["rss_mib"] = numeric_column(df, "rss").apply(bytes_to_mib)
    df["vms_mib"] = numeric_column(df, "vms").apply(bytes_to_mib)
    render_alt_bar_chart("Top RSS Consumers", df, "process", "rss_mib", height=260)
    render_alt_bar_chart("Top Virtual Memory Consumers", df, "process", "vms_mib", height=220)


def render_distribution(title: str, rows: list[dict], column: str, height: int = 225) -> None:
    df = frame(rows)
    if df.empty or column not in df:
        section_title(title)
        st.info(f"No {title.lower()} data available yet.")
        return
    counts = df[column].fillna("unknown").value_counts().reset_index()
    counts.columns = [column, "count"]
    render_alt_bar_chart(title, counts, column, "count", height=height)


def render_pipeline_health(counts: dict, ages: dict[str, int | None]) -> None:
    section_title("Pipeline Health", "Freshness is based on actual database timestamps, not assumed service state")
    services = [
        ("Collector", "collector", counts.get("memory_metrics", 0), "memory rows"),
        ("Graph Builder", "graph", counts.get("graph_snapshots", 0), "snapshots"),
        ("Inference", "inference", counts.get("predictions", 0), "predictions"),
        ("Recommendations", "recommendations", counts.get("recommendations", 0), "actions"),
    ]
    for label, key, count, unit in services:
        state = freshness_state(ages.get(key))
        st.markdown(
            f"""
            <div class="list-card {state}">
              <div class="list-title">{safe_text(label)} {status_pill(freshness_label(ages.get(key)), state)}</div>
              <div class="list-body">{compact_int(count)} {safe_text(unit)} stored</div>
              <div class="list-meta">last update {age_text(ages.get(key))}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_event_cards(event_rows: list[dict]) -> None:
    section_title("Current Alerts", "Most recent prediction-derived runtime events")
    if not event_rows:
        st.info("No active events available yet.")
        return
    for event in event_rows[:5]:
        severity = str(event.get("severity") or "info").lower()
        state = "bad" if severity in {"critical", "high"} else "warn" if severity in {"medium", "warning"} else "neutral"
        st.markdown(
            f"""
            <div class="list-card {state}">
              <div class="list-title">{safe_text(event.get("event_type"))}</div>
              <div class="list-body">{safe_text(event.get("description"))}</div>
              <div class="list-meta">severity {safe_text(event.get("severity"))} | confidence {clamp(event.get("confidence")):.1%} | {timestamp_text(event.get("timestamp"))}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_recommendation_cards(recommendation_rows: list[dict]) -> None:
    section_title("Recommended Actions", "Current game-theoretic process recommendations")
    if not recommendation_rows:
        st.info("No recommendations available yet.")
        return
    for rec in recommendation_rows[:5]:
        risk = str(rec.get("risk_level") or "low").lower()
        state = "bad" if risk in {"critical", "high"} else "warn" if risk == "medium" else "neutral"
        st.markdown(
            f"""
            <div class="list-card {state}">
              <div class="list-title">{safe_text(rec.get("action"))} process {safe_text(rec.get("process_pid"))}</div>
              <div class="list-body">{safe_text(rec.get("reason"))}</div>
              <div class="list-meta">utility {float(rec.get("utility") or 0.0):.4f} | confidence {clamp(rec.get("confidence")):.1%} | risk {safe_text(rec.get("risk_level"))}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def apply_style() -> None:
    st.markdown(
        """
        <style>
        :root {
            --bg: #090d0b;
            --panel: #101614;
            --panel-2: #141c19;
            --line: #26352f;
            --text: #eef7f1;
            --muted: #9fb0a8;
            --green: #36d399;
            --cyan: #38bdf8;
            --amber: #f59e0b;
            --red: #f43f5e;
            --violet: #a78bfa;
        }
        .stApp {
            background: var(--bg);
            color: var(--text);
        }
        .block-container {
            padding-top: 1.1rem;
            padding-bottom: 2rem;
            max-width: 1480px;
        }
        [data-testid="stHeader"], #MainMenu, footer {
            visibility: hidden;
            height: 0;
        }
        h1, h2, h3, p, label, span {
            letter-spacing: 0;
        }
        [data-testid="stSidebar"] {
            background: #0d1311;
            border-right: 1px solid var(--line);
        }
        .compact-title {
            padding: 0.35rem 0 0.55rem 0;
            border-bottom: 1px solid var(--line);
            margin-bottom: 0.8rem;
        }
        .eyebrow {
            color: var(--green);
            text-transform: uppercase;
            font-size: 0.78rem;
            font-weight: 700;
        }
        .app-title {
            color: var(--text);
            font-size: 2.1rem;
            font-weight: 800;
            line-height: 1.1;
            margin-top: 0.15rem;
        }
        .app-subtitle {
            color: var(--muted);
            margin-top: 0.4rem;
            max-width: 760px;
            font-size: 0.98rem;
        }
        .topbar-meta {
            display: flex;
            gap: 0.45rem;
            flex-wrap: wrap;
            justify-content: flex-end;
            min-width: 260px;
        }
        .pill {
            display: inline-flex;
            border: 1px solid var(--line);
            border-radius: 999px;
            padding: 0.28rem 0.6rem;
            color: var(--muted);
            background: #111816;
            font-size: 0.78rem;
            font-weight: 700;
        }
        .pill.good { color: var(--green); border-color: rgba(54, 211, 153, 0.45); }
        .pill.watch { color: var(--cyan); border-color: rgba(56, 189, 248, 0.45); }
        .pill.warn { color: var(--amber); border-color: rgba(245, 158, 11, 0.45); }
        .pill.bad { color: var(--red); border-color: rgba(244, 63, 94, 0.45); }
        .command-strip {
            display: flex;
            flex-wrap: wrap;
            gap: 0.45rem;
            margin-bottom: 1rem;
        }
        .command-strip span {
            background: #0e1512;
            border: 1px solid var(--line);
            border-radius: 6px;
            color: #bce7cb;
            font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
            font-size: 0.8rem;
            padding: 0.35rem 0.55rem;
        }
        .command-strip .pill {
            font-family: inherit;
            background: #111816;
            border-radius: 999px;
            padding: 0.35rem 0.65rem;
        }
        .metric-card {
            position: relative;
            background: var(--panel);
            border: 1px solid var(--line);
            border-radius: 8px;
            padding: 0.82rem 0.88rem;
            min-height: 104px;
            overflow: hidden;
        }
        .metric-card:before, .list-card:before {
            content: "";
            position: absolute;
            left: 0;
            top: 0;
            bottom: 0;
            width: 4px;
            background: var(--muted);
        }
        .metric-card.good:before, .list-card.good:before { background: var(--green); }
        .metric-card.watch:before, .list-card.watch:before { background: var(--cyan); }
        .metric-card.warn:before, .list-card.warn:before { background: var(--amber); }
        .metric-card.bad:before, .list-card.bad:before { background: var(--red); }
        .metric-label {
            color: var(--muted);
            font-size: 0.78rem;
            font-weight: 700;
            text-transform: uppercase;
            white-space: normal;
        }
        .metric-value {
            color: var(--text);
            font-size: 1.55rem;
            font-weight: 800;
            line-height: 1.1;
            margin-top: 0.32rem;
            overflow-wrap: anywhere;
        }
        .metric-detail {
            color: var(--muted);
            font-size: 0.8rem;
            margin-top: 0.34rem;
        }
        .section-heading {
            margin-top: 0.7rem;
            margin-bottom: 0.45rem;
        }
        .section-title {
            color: var(--text);
            font-size: 1.04rem;
            font-weight: 800;
        }
        .section-subtitle {
            color: var(--muted);
            font-size: 0.84rem;
            margin-top: 0.12rem;
        }
        .progress-row {
            display: grid;
            grid-template-columns: 132px 1fr 58px;
            gap: 0.65rem;
            align-items: center;
            background: var(--panel);
            border: 1px solid var(--line);
            border-radius: 8px;
            padding: 0.58rem 0.7rem;
            margin-bottom: 0.45rem;
        }
        .progress-name {
            color: var(--text);
            font-size: 0.86rem;
            font-weight: 700;
        }
        .progress-value {
            color: var(--muted);
            font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
            font-size: 0.8rem;
            text-align: right;
        }
        .progress-shell {
            height: 9px;
            background: #1c2521;
            border-radius: 999px;
            overflow: hidden;
        }
        .progress-fill {
            height: 100%;
            border-radius: 999px;
            background: var(--green);
        }
        .progress-fill.watch { background: var(--cyan); }
        .progress-fill.warn { background: var(--amber); }
        .progress-fill.bad { background: var(--red); }
        .progress-fill.neutral { background: var(--violet); }
        .list-card {
            position: relative;
            background: var(--panel);
            border: 1px solid var(--line);
            border-radius: 8px;
            padding: 0.72rem 0.85rem 0.72rem 1rem;
            margin-bottom: 0.55rem;
        }
        .list-title {
            color: var(--text);
            font-weight: 800;
            font-size: 0.95rem;
        }
        .list-body {
            color: var(--muted);
            font-size: 0.84rem;
            margin-top: 0.18rem;
        }
        .list-meta {
            color: #c3d0ca;
            font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
            font-size: 0.75rem;
            margin-top: 0.42rem;
        }
        div[data-testid="stDataFrame"] {
            border: 1px solid var(--line);
            border-radius: 8px;
        }
        div[data-testid="stVegaLiteChart"] {
            background: var(--panel);
            border: 1px solid var(--line);
            border-radius: 8px;
            padding: 0.5rem;
        }
        code {
            color: #b9f5cd !important;
        }
        @media (max-width: 900px) {
            .app-title {
                font-size: 1.55rem;
            }
            .progress-row {
                grid-template-columns: 1fr;
            }
            .progress-value {
                text-align: left;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def main() -> None:
    config = load_config("./config/default.yaml")
    db_path = config["collector"]["sqlite_path"]
    st.set_page_config(page_title="Linux Memory Intelligence", layout="wide")
    apply_style()

    with st.sidebar:
        st.header("Dashboard")
        row_limit = st.slider("Rows to load", min_value=50, max_value=1000, value=250, step=50)
        auto_refresh = st.checkbox("Auto refresh view", value=False)
        refresh_seconds = st.slider("Refresh interval seconds", min_value=5, max_value=60, value=15, step=5)
        if st.button("Refresh Now", width="stretch"):
            st.rerun()
        st.caption("Auto refresh only reloads the page. Data updates require collector, graph, and inference services to be running.")
        st.divider()
        st.caption("Operational modes")
        st.code("bash run.sh\nbash run.sh dashboard-only\nbash run.sh evaluate", language="bash")

    counts = load_counts(db_path)
    memory_rows = load_recent_rows(db_path, "memory_metrics", row_limit)
    prediction_rows = load_recent_rows(db_path, "predictions", row_limit)
    event_rows = load_recent_rows(db_path, "events", 80)
    recommendation_rows = load_recent_rows(db_path, "recommendations", 80)
    snapshot_rows = load_recent_rows(db_path, "graph_snapshots", min(row_limit, 250))
    graph_metadata_rows = load_recent_rows(db_path, "graph_metadata", min(row_limit, 250))
    top_processes = load_top_processes(db_path, 12)

    latest_metric = memory_rows[0] if memory_rows else {}
    latest_prediction = prediction_rows[0] if prediction_rows else None
    score = health_score(latest_prediction)
    ages = {
        "collector": row_age_seconds(latest_metric),
        "graph": row_age_seconds(snapshot_rows[0] if snapshot_rows else None),
        "inference": row_age_seconds(latest_prediction),
        "events": row_age_seconds(event_rows[0] if event_rows else None),
        "recommendations": row_age_seconds(recommendation_rows[0] if recommendation_rows else None),
    }

    with st.sidebar:
        st.divider()
        st.caption("Data freshness")
        st.write(f"Collector: {freshness_label(ages['collector'])} ({age_text(ages['collector'])})")
        st.write(f"Graph: {freshness_label(ages['graph'])} ({age_text(ages['graph'])})")
        st.write(f"Inference: {freshness_label(ages['inference'])} ({age_text(ages['inference'])})")
        if any(freshness_state(ages[key]) == "bad" for key in ["collector", "graph", "inference"]):
            st.warning("Runtime data is stale. Start the full pipeline with bash run.sh, or start collector, graph, and inference services.")

    render_header(counts, latest_prediction, score, db_path, ages)
    render_kpis(counts, latest_prediction, latest_metric, score, ages)

    st.divider()
    overview_left, overview_right = st.columns([1.05, 1.65])
    with overview_left:
        render_status_block(counts, latest_prediction)
        render_prediction_summary(latest_prediction)
    with overview_right:
        render_memory_overview(latest_metric)
        render_memory_chart(memory_rows)

    st.divider()
    predictions_left, predictions_right = st.columns([1.45, 0.95])
    with predictions_left:
        render_prediction_chart(prediction_rows)
    with predictions_right:
        render_pipeline_health(counts, ages)

    st.divider()
    runtime_left, runtime_right = st.columns([1, 1])
    with runtime_left:
        render_process_chart(top_processes)
    with runtime_right:
        render_graph_chart(snapshot_rows, graph_metadata_rows)

    st.divider()
    action_left, action_right = st.columns([1, 1])
    with action_left:
        render_event_cards(event_rows)
    with action_right:
        render_recommendation_cards(recommendation_rows)

    st.divider()
    with st.expander("Detailed Runtime Tables", expanded=False):
        tab1, tab2, tab3, tab4 = st.tabs(["Predictions", "Memory", "Graph", "Processes"])
        with tab1:
            render_table("Prediction Rows", prediction_rows, height=360)
        with tab2:
            render_table("Memory Metric Rows", memory_rows, height=360)
        with tab3:
            render_table("Graph Metadata", graph_metadata_rows, height=360)
        with tab4:
            render_table("Top Process Rows", top_processes, height=360)

    if auto_refresh:
        time.sleep(refresh_seconds)
        st.rerun()


if __name__ == "__main__":
    main()
