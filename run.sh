#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

if [[ -d venv ]]; then
  source venv/bin/activate
fi

echo "Starting Graph Memory Intelligence framework..."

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

streamlit run dashboard/app.py --server.port "$(python3 - <<'PY'
from utils.config import load_config
print(load_config("./config/default.yaml")["dashboard"]["port"])
PY
)"
