#!/usr/bin/env bash
# Complete setup and validation script for the new dataset generation pipeline

set -euo pipefail
cd "$(dirname "$0")"

# Colors
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${BLUE}╔════════════════════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║  Linux Memory Intelligence - Dataset Generation Setup          ║${NC}"
echo -e "${BLUE}╚════════════════════════════════════════════════════════════════╝${NC}"
echo ""

# Step 1: Verify environment
echo -e "${YELLOW}[1/4] Verifying environment...${NC}"
if ! command -v python3 &> /dev/null; then
  echo "❌ Python 3 not found"
  exit 1
fi
PY_VERSION=$(python3 --version | cut -d' ' -f2)
echo "✅ Python $PY_VERSION found"

# Step 2: Create and activate venv
echo ""
echo -e "${YELLOW}[2/4] Setting up Python environment...${NC}"
if [[ ! -d venv ]]; then
  echo "Creating virtual environment..."
  python3 -m venv venv
fi
source venv/bin/activate
echo "✅ Virtual environment ready"

# Step 3: Install dependencies
echo ""
echo -e "${YELLOW}[3/4] Installing dependencies...${NC}"
venv/bin/pip install -q --upgrade pip
venv/bin/pip install -q -r requirements.txt
echo "✅ Dependencies installed"

# Step 4: Verify tools
echo ""
echo -e "${YELLOW}[4/4] Verifying required tools...${NC}"

# Check for stress-ng
if ! command -v stress-ng &> /dev/null; then
  echo "⚠️  stress-ng not found. Installing..."
  sudo apt-get update -qq
  sudo apt-get install -y -qq stress-ng
  echo "✅ stress-ng installed"
else
  echo "✅ stress-ng available"
fi

# Initialize database
echo ""
echo -e "${YELLOW}Initializing database...${NC}"
python3 -c "from database.schema import initialize_database; initialize_database('./data/memory_intelligence.db')"
mkdir -p data logs ipc
echo "✅ Database schema initialized"

echo ""
echo -e "${GREEN}╔════════════════════════════════════════════════════════════════╗${NC}"
echo -e "${GREEN}║             Setup Complete! Ready to generate dataset          ║${NC}"
echo -e "${GREEN}╚════════════════════════════════════════════════════════════════╝${NC}"
echo ""
echo "Next steps:"
echo ""
echo "  1. Generate real Linux kernel dataset:"
echo "     ${BLUE}bash generate_dataset.sh${NC}"
echo ""
echo "  2. View generated data:"
echo "     ${BLUE}sqlite3 ./data/memory_intelligence.db${NC}"
echo ""
echo "  3. Train GNN model:"
echo "     ${BLUE}bash run.sh${NC}"
echo ""
echo "Documentation:"
echo "  - Dataset Generation: ./docs/dataset_generation.md"
echo "  - Architecture: ./docs/architecture.md"
echo "  - API Reference: ./docs/api.md"
echo ""
