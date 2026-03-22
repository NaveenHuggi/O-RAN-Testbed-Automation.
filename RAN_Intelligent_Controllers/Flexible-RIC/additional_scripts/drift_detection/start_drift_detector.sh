#!/bin/bash
# Start Drift Detector
# Uses Isolation Forest + Moving Average Deviation

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

# Clear previous logs
rm -f logs/*.log logs/*.csv

echo -e "${GREEN}======================================================================${NC}"
echo -e "${GREEN}   Isolation_Forest-BASED DRIFT DETECTION SYSTEM${NC}"
echo -e "${GREEN}   Version: 2.4.1 (Production)${NC}"
echo -e "${GREEN}======================================================================${NC}"

# Check virtual environment
if [ ! -d ".venv" ]; then
    echo -e "${RED}Virtual environment not found!${NC}"
    echo "Creating..."
    python3 -m venv .venv
    .venv/bin/pip install -r requirements.txt
fi

# Activate venv and run
source .venv/bin/activate

# Check if already running
if pgrep -f "drift_detector.py" > /dev/null; then
    echo -e "${YELLOW}Drift detector is already running (PID $(pgrep -f drift_detector.py))${NC}"
    read -p "Restart? (y/n) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        pkill -f "drift_detector.py"
        sleep 1
    else
        exit 0
    fi
fi

# Run in background
nohup python3 drift_detector.py > logs/drift_detector_console.log 2>&1 &
PID=$!

echo -e "${GREEN}Isolation-Foresr Drift Detector started (PID $PID)${NC}"
echo -e "${YELLOW}Logs: tail -f logs/drift_detector.log${NC}"
