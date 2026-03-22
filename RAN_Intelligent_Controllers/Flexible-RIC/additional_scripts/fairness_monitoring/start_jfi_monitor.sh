#!/bin/bash
#
# Start JFI (Jain's Fairness Index) Monitoring System
#

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
VENV_DIR="$SCRIPT_DIR/../drift_detection/.venv"

echo "=========================================="
echo "  Jain's Fairness Index Monitor"
echo "=========================================="

# Check if venv exists
if [ ! -d "$VENV_DIR" ]; then
    echo "Creating Python virtual environment..."
    python3 -m venv "$VENV_DIR"
    source "$VENV_DIR/bin/activate"
    pip install pandas numpy
else
    source "$VENV_DIR/bin/activate"
fi

# Create logs directory
mkdir -p "$SCRIPT_DIR/logs"

echo "Starting JFI Monitor..."
echo "Dashboard: file://$SCRIPT_DIR/jfi_dashboard.html"
echo ""

# Open dashboard in browser (if available)
if command -v xdg-open &> /dev/null; then
    xdg-open "$SCRIPT_DIR/jfi_dashboard.html" 2>/dev/null &
fi

# Run monitor
python3 "$SCRIPT_DIR/jfi_monitor.py"
