#!/bin/bash
# Start Jain's Fairness Index Logger
# Monitors UE resource allocation fairness in real-time

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${GREEN}======================================================================${NC}"
echo -e "${GREEN}Jain's Fairness Index Logger - Startup${NC}"
echo -e "${GREEN}======================================================================${NC}"

# Check if virtual environment exists
if [ ! -d "$SCRIPT_DIR/.venv" ]; then
    echo -e "${YELLOW}Creating virtual environment...${NC}"
    cd "$SCRIPT_DIR"
    python3 -m venv .venv
    .venv/bin/pip install --upgrade pip
    .venv/bin/pip install -r requirements.txt
fi

# Check if already running
if pgrep -f "jains_fairness_logger.py" > /dev/null; then
    echo -e "${YELLOW}⚠ JFI logger already running${NC}"
    echo -e "${YELLOW}PID: $(pgrep -f jains_fairness_logger.py)${NC}"
    read -p "Kill existing process and restart? (y/n) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        pkill -f "jains_fairness_logger.py"
        sleep 1
        echo -e "${GREEN}✓ Killed existing process${NC}"
    else
        exit 0
    fi
fi

echo -e "${GREEN}Starting Jain's Fairness Index Logger...${NC}"

# Start in background
cd "$SCRIPT_DIR"
nohup .venv/bin/python3 jains_fairness_logger.py > logs/jfi_console.log 2>&1 &
JFI_PID=$!

# Wait and check
sleep 2

if ps -p $JFI_PID > /dev/null 2>&1; then
    echo -e "${GREEN}✓ JFI Logger started successfully${NC}"
    echo -e "${GREEN}  PID: $JFI_PID${NC}"
    echo ""
    echo -e "${YELLOW}Monitor with:${NC}"
    echo "  tail -f $SCRIPT_DIR/logs/jfi_logger.log"
    echo "  tail -f $SCRIPT_DIR/logs/jains_fairness_index.csv"
    echo ""
    echo -e "${YELLOW}Stop with:${NC}"
    echo "  kill $JFI_PID"
    echo ""
else
    echo -e "${YELLOW}✗ Failed to start${NC}"
    cat logs/jfi_console.log
    exit 1
fi

echo -e "${GREEN}======================================================================${NC}"
