#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

# Activate venv if it exists
if [[ -d venv ]]; then
  source venv/bin/activate
fi

echo "╔════════════════════════════════════════════════════════════════╗"
echo "║  Linux Memory Intelligence - Real Dataset Generation Pipeline  ║"
echo "╚════════════════════════════════════════════════════════════════╝"
echo ""
echo "This script will:"
echo "  1. Collect baseline memory metrics"
echo "  2. Execute realistic workloads (stress-ng)"
echo "  3. Build dynamic memory graphs"
echo "  4. Generate temporal sequences"
echo "  5. Validate dataset completeness"
echo "  6. Prepare data for GNN training"
echo ""
echo "Estimated duration: 15-20 minutes"
echo "Required: stress-ng must be installed"
echo ""
read -p "Continue? (y/n) " -n 1 -r
echo
if [[ ! $REPLY =~ ^[Yy]$ ]]; then
  echo "Cancelled."
  exit 1
fi

# Check if stress-ng is available
if ! command -v stress-ng &> /dev/null; then
  echo "Installing stress-ng..."
  sudo apt-get update
  sudo apt-get install -y stress-ng
fi

echo ""
echo "Starting dataset generation pipeline..."
python3 -m dataset.generate_dataset
echo ""
echo "Dataset generation complete!"
echo "Check ./logs/ for detailed logs"
echo "View database: sqlite3 ./data/memory_intelligence.db"
