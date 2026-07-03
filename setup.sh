#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

echo "Checking for Python virtual environment support..."
if python3 -m venv --help >/dev/null 2>&1; then
  echo "Creating Python virtual environment..."
  python3 -m venv venv
  PYTHON_BIN="venv/bin/python3"
  PIP_BIN="venv/bin/pip"
else
  echo "venv unavailable; using system Python with --break-system-packages..."
  PYTHON_BIN="python3"
  PIP_BIN="python3 -m pip"
fi

echo "Installing Python dependencies..."
$PIP_BIN install --upgrade pip || $PIP_BIN install --upgrade pip --break-system-packages
$PIP_BIN install -r requirements.txt || $PIP_BIN install -r requirements.txt --break-system-packages

echo "Initializing database schema..."
$PYTHON_BIN -c 'from database.schema import initialize_database; initialize_database("./data/memory_intelligence.db")'

mkdir -p data logs ipc

cat > config/default.yaml <<'EOF'
collector:
  interval_seconds: 1
  sqlite_path: ./data/memory_intelligence.db
  metrics:
    - ram
    - swap
    - page_faults
    - huge_pages
    - numa
    - buddy
    - page_cache
    - slab
    - dirty
    - oom
    - rss
    - vms
    - zones

ebpf:
  enabled: false
  sqlite_path: ./data/memory_intelligence.db
  interval_seconds: 1
graph:
  snapshot_interval: 1
  sqlite_path: ./data/memory_intelligence.db
dataset:
  sequence_length: 4
  predict_horizon: 1
  sqlite_path: ./data/memory_intelligence.db
model:
  hidden_channels: 128
  num_layers: 3
  lr: 0.001
  epochs: 5
  batch_size: 8
  checkpoint_path: ./data/gnn_checkpoint.pt
game:
  sqlite_path: ./data/memory_intelligence.db
  swap_cost: 1.3
  huge_page_reward: 0.8
  delay_penalty: 0.4
ipc:
  zmq_pub: "ipc://./ipc/collector.sock"
  zmq_sub: "ipc://./ipc/feature.sock"
dashboard:
  port: 8501
EOF

echo "Setup complete."
