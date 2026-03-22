#!/bin/bash
#
# Test script for reporting system setup
# Runs validation checks using the virtual environment
#

set -euo pipefail

SCRIPT_DIR=$(dirname "$(realpath "$0")")
cd "$SCRIPT_DIR"

VENV_DIR="reporting/.venv"

if [ ! -d "$VENV_DIR" ]; then
    echo "Error: Virtual environment not found"
    echo "Please run: ./setup_reporting.sh"
    exit 1
fi

echo "Testing reporting system configuration..."
echo ""

# Activate virtual environment and run test
source "$VENV_DIR/bin/activate"
python3 reporting/test_configuration.py
EXIT_CODE=$?
deactivate

exit $EXIT_CODE
