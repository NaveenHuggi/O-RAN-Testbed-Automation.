#!/bin/bash
#
# O-RAN Testbed Performance Report Generator
# Automated execution of test scenarios and report generation
#

set -euo pipefail

SCRIPT_DIR=$(dirname "$(realpath "$0")")
cd "$SCRIPT_DIR"

echo "=========================================="
echo "O-RAN Testbed Performance Report Generator"
echo "=========================================="
echo ""

# Check Python version
if ! command -v python3 &> /dev/null; then
    echo "Error: Python 3 is required but not installed"
    exit 1
fi

PYTHON_VERSION=$(python3 --version | awk '{print $2}')
echo "Using Python $PYTHON_VERSION"

# Check for virtual environment
echo ""
echo "Checking dependencies..."
VENV_DIR="reporting/.venv"

if [ ! -d "$VENV_DIR" ] || [ ! -f "$VENV_DIR/.installed" ]; then
    echo ""
    echo "Virtual environment not found or incomplete."
    echo ""
    echo "Please run the setup script first:"
    echo "  ./setup_reporting.sh"
    echo ""
    echo "This will create a Python virtual environment and install all dependencies."
    exit 1
else
    echo "✓ Virtual environment ready"
fi

# Parse arguments
SCENARIOS=""
CONFIG_FILE="reporting/config.yaml"

while [[ $# -gt 0 ]]; do
    case $1 in
        --scenarios)
            shift
            SCENARIOS="$@"
            break
            ;;
        --config)
            CONFIG_FILE="$2"
            shift 2
            ;;
        --help)
            echo "Usage: $0 [OPTIONS]"
            echo ""
            echo "Options:"
            echo "  --scenarios <list>    Run specific scenarios (space-separated)"
            echo "  --config <file>       Use custom config file (default: reporting/config.yaml)"
            echo "  --help                Show this help message"
            echo ""
            echo "Examples:"
            echo "  $0                                    # Run all scenarios"
            echo "  $0 --scenarios baseline scalability_light"
            echo ""
            exit 0
            ;;
        *)
            echo "Unknown option: $1"
            echo "Use --help for usage information"
            exit 1
            ;;
    esac
done

# Verify config file exists
if [ ! -f "$CONFIG_FILE" ]; then
    echo "Error: Configuration file not found: $CONFIG_FILE"
    exit 1
fi

echo ""
echo "Configuration: $CONFIG_FILE"
if [ -n "$SCENARIOS" ]; then
    echo "Scenarios: $SCENARIOS"
else
    echo "Scenarios: All configured scenarios"
fi

echo ""
echo "=========================================="
echo "IMPORTANT: Pre-flight Checks"
echo "=========================================="
echo ""
echo "1. Ensure no other tests are running on the testbed"
echo "2. The testbed will be started/stopped automatically"
echo "3. Test execution may take 1-2 hours for all scenarios"
echo "4. You can press Ctrl+C to cancel (graceful cleanup)"
echo ""
read -p "Continue? (y/N): " -n 1 -r
echo ""

if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    echo "Cancelled by user"
    exit 0
fi

echo ""
echo "=========================================="
echo "Starting Report Generation"
echo "=========================================="
echo ""

# Activate virtual environment
source "$VENV_DIR/bin/activate"

# Build Python command
PYTHON_CMD="python3 reporting/report_generator.py --config $CONFIG_FILE"

if [ -n "$SCENARIOS" ]; then
    PYTHON_CMD="$PYTHON_CMD --scenarios $SCENARIOS"
fi

# Run report generator
$PYTHON_CMD

EXIT_CODE=$?

# Deactivate virtual environment
deactivate

echo ""
if [ $EXIT_CODE -eq 0 ]; then
    echo "=========================================="
    echo "Report generation completed successfully!"
    echo "=========================================="
    echo ""
    echo "Check the reports/ directory for output"
    echo ""
    
    # Find the latest report directory
    LATEST_REPORT=$(ls -td reports/report_* 2>/dev/null | head -n1)
    
    if [ -n "$LATEST_REPORT" ]; then
        echo "Latest report: $LATEST_REPORT"
        echo "  - HTML report: $LATEST_REPORT/index.html"
        echo "  - JSON results: $LATEST_REPORT/results.json"
        echo ""
        echo "To view the HTML report, open:"
        echo "  file://$(realpath $LATEST_REPORT/index.html)"
        echo ""
    fi
else
    echo "=========================================="
    echo "Report generation failed"
    echo "=========================================="
    echo ""
    echo "Check the log file: reporting/report_generation.log"
    echo ""
fi

exit $EXIT_CODE
