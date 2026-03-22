#!/bin/bash
#
# Setup script for O-RAN Testbed Performance Report Generator
# Creates virtual environment and installs dependencies
#

set -euo pipefail

SCRIPT_DIR=$(dirname "$(realpath "$0")")
cd "$SCRIPT_DIR"

echo "=========================================="
echo "Report Generator - Setup"
echo "=========================================="
echo ""

# Check Python version
if ! command -v python3 &> /dev/null; then
    echo "Error: Python 3 is required but not installed"
    exit 1
fi

PYTHON_VERSION=$(python3 --version | awk '{print $2}')
echo "Found Python $PYTHON_VERSION"

# Check if python3-venv is installed
if ! python3 -m venv --help &> /dev/null; then
    echo ""
    echo "Error: python3-venv is not installed"
    echo "Please install it with:"
    echo "  sudo apt-get install python3-venv python3-full"
    exit 1
fi

# Create virtual environment
VENV_DIR="reporting/.venv"

if [ -d "$VENV_DIR" ]; then
    echo "Virtual environment already exists at $VENV_DIR"
    read -p "Recreate it? (y/N): " -n 1 -r
    echo ""
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        echo "Removing existing virtual environment..."
        rm -rf "$VENV_DIR"
    else
        echo "Using existing virtual environment"
    fi
fi

if [ ! -d "$VENV_DIR" ]; then
    echo ""
    echo "Creating virtual environment..."
    python3 -m venv "$VENV_DIR"
    echo "✓ Virtual environment created"
fi

# Activate virtual environment
echo ""
echo "Installing dependencies..."
source "$VENV_DIR/bin/activate"

# Upgrade pip
pip install --upgrade pip > /dev/null 2>&1

# Install requirements
if pip install -r reporting/requirements.txt; then
    echo "✓ All dependencies installed successfully"
else
    echo "⚠ Warning: Some dependencies may have failed to install"
    echo "  Check the output above for details"
fi

deactivate

# Mark as installed
touch "$VENV_DIR/.installed"

echo ""
echo "=========================================="
echo "Setup Complete!"
echo "=========================================="
echo ""
echo "Virtual environment ready at: $VENV_DIR"
echo ""
echo "Next steps:"
echo "  1. Test configuration:"
echo "     ./test_reporting_setup.sh"
echo ""
echo "  2. Generate a quick test report:"
echo "     ./generate_performance_report.sh --scenarios baseline"
echo ""
