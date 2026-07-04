#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

MODE="${1:-full}"

if [[ -d venv ]]; then
  source venv/bin/activate
fi

usage() {
  cat <<'EOF'
Graph Memory Intelligence launcher

Usage:
  bash run.sh [mode]

Modes:
  full             Initialize, train, start collector, graph builder, inference, and dashboard
  dashboard-only   Initialize database and start only the Streamlit dashboard
  train-only       Initialize data and train the GNN model
  collect-only     Start only the memory collector service
  graph-only       Start only the graph snapshot builder service
  inference-only   Start only the inference service
  evaluate         Generate evaluation reports under data/evaluation
  regenerate       Rebuild temporal sequences from available graph snapshots
  reset            Delete runtime database and checkpoint; requires CONFIRM_RESET=yes
  help             Show this help
EOF
}

dashboard_port() {
  python3 - <<'PY'
from utils.config import load_config
print(load_config("./config/default.yaml")["dashboard"]["port"])
PY
}

initialize_runtime() {
  python3 - <<'PY'
from database.schema import initialize_database
from database.access import DatabaseClient
from dataset.sequence_generator import TemporalSequenceGenerator
from graph.builder import GraphBuilder
from collector.comprehensive_collector import ComprehensiveMemoryCollector
from utils.config import load_config

config = load_config("./config/default.yaml")
initialize_database(config["collector"]["sqlite_path"])
db = DatabaseClient(config["collector"]["sqlite_path"])
if db.count_memory_metrics() == 0:
    ComprehensiveMemoryCollector(config).collect()
if db.count_graph_snapshots() == 0:
    GraphBuilder(config).build_snapshot()
db.close()
TemporalSequenceGenerator(config).generate_sequences(min_snapshot_count=1)
PY
}

reset_runtime() {
  if [[ "${CONFIRM_RESET:-}" != "yes" ]]; then
    echo "Refusing to reset without confirmation."
    echo "Run: CONFIRM_RESET=yes bash run.sh reset"
    exit 2
  fi
  python3 - <<'PY'
from pathlib import Path
from utils.config import load_config

config = load_config("./config/default.yaml")
paths = [
    Path(config["collector"]["sqlite_path"]),
    Path("./data/gnn_checkpoint.pt"),
]
for path in paths:
    if path.exists():
        path.unlink()
        print(f"deleted {path}")
PY
}

case "$MODE" in
  help|--help|-h)
    usage
    exit 0
    ;;
  reset)
    reset_runtime
    exit 0
    ;;
esac

echo "Starting Graph Memory Intelligence framework in '$MODE' mode..."

case "$MODE" in
  full|dashboard-only|train-only|regenerate|evaluate)
    initialize_runtime
    ;;
esac

case "$MODE" in
  dashboard-only)
    streamlit run dashboard/app.py --server.port "$(dashboard_port)"
    exit 0
    ;;
  train-only)
    python3 -m training
    exit 0
    ;;
  collect-only)
    python3 -m collector
    exit 0
    ;;
  graph-only)
    python3 -m graph
    exit 0
    ;;
  inference-only)
    python3 -m inference
    exit 0
    ;;
  evaluate)
    python3 -m evaluation.run_evaluation
    exit 0
    ;;
  regenerate)
    python3 - <<'PY'
from dataset.sequence_generator import TemporalSequenceGenerator
from utils.config import load_config

config = load_config("./config/default.yaml")
count = TemporalSequenceGenerator(config).generate_sequences(min_snapshot_count=1, refresh_existing=True)
print(f"temporal_sequences_refreshed={count}")
PY
    exit 0
    ;;
  full)
    ;;
  *)
    echo "Unknown mode: $MODE"
    usage
    exit 2
    ;;
esac

if ! python3 -m training; then
  echo "Training skipped: not enough temporal graph data yet. Live collection and inference will continue."
fi

pids=()
cleanup() {
  for pid in "${pids[@]}"; do
    kill "$pid" 2>/dev/null || true
  done
}
trap cleanup EXIT INT TERM

python3 -m collector &
pids+=("$!")

python3 -m graph &
pids+=("$!")

python3 -m inference &
pids+=("$!")

streamlit run dashboard/app.py --server.port "$(dashboard_port)"
