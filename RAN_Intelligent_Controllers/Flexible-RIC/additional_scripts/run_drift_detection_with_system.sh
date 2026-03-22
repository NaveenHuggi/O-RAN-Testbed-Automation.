#!/bin/bash
#
# NIST-developed software is provided by NIST as a public service. You may use,
# copy, and distribute copies of the software in any medium, provided that you
# keep intact this entire notice. You may improve, modify, and create derivative
# works of the software or any portion of the software, and you may copy and
# distribute such modifications or works. Modified works should carry a notice
# stating that you changed the software and should note the date and nature of
# any such change. Please explicitly acknowledge the National Institute of
# Standards and Technology as the source of the software.
#
# NIST-developed software is expressly provided "AS IS." NIST MAKES NO WARRANTY
# OF ANY KIND, EXPRESS, IMPLIED, IN FACT, OR ARISING BY OPERATION OF LAW,
# INCLUDING, WITHOUT LIMITATION, THE IMPLIED WARRANTY OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE, NON-INFRINGEMENT, AND DATA ACCURACY. NIST
# NEITHER REPRESENTS NOR WARRANTS THAT THE OPERATION OF THE SOFTWARE WILL BE
# UNINTERRUPTED OR ERROR-FREE, OR THAT ANY DEFECTS WILL BE CORRECTED. NIST DOES
# NOT WARRANT OR MAKE ANY REPRESENTATIONS REGARDING THE USE OF THE SOFTWARE OR
# THE RESULTS THEREOF, INCLUDING BUT NOT LIMITED TO THE CORRECTNESS, ACCURACY,
# RELIABILITY, OR USEFULNESS OF THE SOFTWARE.
#
# You are solely responsible for determining the appropriateness of using and
# distributing the software and you assume all risks associated with its use,
# including but not limited to the risks and costs of program errors, compliance
# with applicable laws, damage to or loss of data, programs or equipment, and
# the unavailability or interruption of operation. This software is not intended
# to be used in any situation where a failure could cause risk of injury or
# damage to property. The software developed by NIST employees is not subject to
# copyright protection within the United States.

# Exit immediately if a command fails
set -e

APTVARS="NEEDRESTART_MODE=l NEEDRESTART_SUSPEND=1 DEBIAN_FRONTEND=noninteractive"
if ! command -v realpath &>/dev/null; then
    echo "Package \"coreutils\" not found, installing..."
    sudo env $APTVARS apt-get install -y coreutils
fi

CURRENT_DIR=$(pwd)
SCRIPT_DIR=$(dirname "$(realpath "$0")")
PARENT_DIR=$(dirname "$SCRIPT_DIR")
TESTBED_ROOT=$(dirname "$(dirname "$PARENT_DIR")")

cd "$PARENT_DIR"

echo "=============================================="
echo "Drift Detection xApp Integration Script"
echo "=============================================="
echo ""

# Check if testbed is running
echo "Checking testbed status..."
cd "$TESTBED_ROOT"
if ! ./is_running.sh | grep -q "RUNNING"; then
    echo "Warning: Testbed components may not be running."
    echo "Please start the testbed first with: ./run.sh"
    read -p "Continue anyway? (y/N) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

# Check if FlexRIC is running
echo "Checking FlexRIC status..."
if ! ./is_running.sh | grep -q "FlexRIC.*RUNNING"; then
    echo "Error: FlexRIC is not running. Please start it first."
    exit 1
fi

# Check if KPM monitor CSV file exists or needs to be started
KPM_CSV_PATH="$PARENT_DIR/logs/KPI_Metrics.csv"
echo "Checking KPM monitor CSV file..."
if [ ! -f "$KPM_CSV_PATH" ] || [ ! -s "$KPM_CSV_PATH" ]; then
    echo "KPM Metrics CSV file not found or empty. Starting KPM monitor xApp..."
    
    # Check if KPM monitor is already running
    if pgrep -f "xapp_kpm_moni_write_to_csv" >/dev/null; then
        echo "KPM monitor xApp is already running."
    else
        echo "Starting KPM monitor xApp in background..."
        cd "$PARENT_DIR"
        nohup ./additional_scripts/run_xapp_kpm_moni_write_to_csv.sh 1000 >logs/kpm_monitor.log 2>&1 &
        KPM_PID=$!
        echo "KPM monitor started (PID: $KPM_PID). Waiting for CSV to be created..."
        
        # Wait for CSV to be created
        for i in {1..30}; do
            if [ -f "$KPM_CSV_PATH" ] && [ -s "$KPM_CSV_PATH" ]; then
                echo "KPM Metrics CSV file created."
                break
            fi
            sleep 1
            echo -n "."
        done
        echo ""
        
        if [ ! -f "$KPM_CSV_PATH" ] || [ ! -s "$KPM_CSV_PATH" ]; then
            echo "Warning: KPM Metrics CSV file not created after 30 seconds."
            echo "The KPM monitor may still be starting. Continuing anyway..."
        fi
    fi
else
    echo "KPM Metrics CSV file found: $KPM_CSV_PATH"
fi

# Update config file paths if needed
DRIFT_APP_DIR="$PARENT_DIR/additional_scripts/drift_detection_xapp"
CONFIG_FILE="$DRIFT_APP_DIR/config/pipeline_config.yaml"

if [ -f "$CONFIG_FILE" ]; then
    echo "Checking configuration file paths..."
    
    # Get actual workspace path (current path)
    ACTUAL_PATH=$(pwd | sed 's|/RAN_Intelligent_Controllers/Flexible-RIC.*||')
    
    # Check if config uses /home/oai/ and update if needed
    if grep -q "/home/oai/" "$CONFIG_FILE"; then
        echo "Updating configuration file paths from /home/oai/ to $ACTUAL_PATH..."
        
        # Backup original config
        cp "$CONFIG_FILE" "${CONFIG_FILE}.bak"
        
        # Update paths
        sed -i "s|/home/oai/O-RAN-Testbed-Automation|$ACTUAL_PATH|g" "$CONFIG_FILE"
        
        # Specifically update CSV path to point to logs/KPI_Metrics.csv
        sed -i "s|csv_path:.*KPI_Metrics.csv|csv_path: $PARENT_DIR/logs/KPI_Metrics.csv|g" "$CONFIG_FILE"
        
        echo "Configuration file paths updated."
    fi
else
    echo "Error: Configuration file not found: $CONFIG_FILE"
    exit 1
fi

# Check if Python environment is set up
echo "Checking Python dependencies..."
cd "$DRIFT_APP_DIR"

if [ -d ".venv" ]; then
    echo "Virtual environment found. Activating..."
    source .venv/bin/activate
elif command -v python3 &>/dev/null; then
    echo "Using system Python. Consider creating a virtual environment for isolation."
    if ! python3 -c "import pandas, numpy, sklearn, tensorflow" 2>/dev/null; then
        echo "Warning: Required Python packages may not be installed."
        echo "Install with: pip install -r requirements.txt"
        read -p "Continue anyway? (y/N) " -n 1 -r
        echo
        if [[ ! $REPLY =~ ^[Yy]$ ]]; then
            exit 1
        fi
    fi
else
    echo "Error: Python 3 not found."
    exit 1
fi

# Parse arguments
STREAM_MODE=true
SKIP_INFLUX=false
FORCE_TRAIN=false

while [[ $# -gt 0 ]]; do
    case $1 in
        --no-stream)
            STREAM_MODE=false
            shift
            ;;
        --skip-influx)
            SKIP_INFLUX=true
            shift
            ;;
        --force-train)
            FORCE_TRAIN=true
            shift
            ;;
        *)
            echo "Unknown option: $1"
            echo "Usage: $0 [--no-stream] [--skip-influx] [--force-train]"
            exit 1
            ;;
    esac
done

# Build command
CMD="python3 run_drift_detection_xapp.py --config config/pipeline_config.yaml"
if [ "$STREAM_MODE" = true ]; then
    CMD="$CMD --stream"
fi
if [ "$SKIP_INFLUX" = true ]; then
    CMD="$CMD --skip-influx"
fi
if [ "$FORCE_TRAIN" = true ]; then
    CMD="$CMD --force-train"
fi

echo ""
echo "=============================================="
echo "Starting Drift Detection xApp"
echo "=============================================="
echo "Command: $CMD"
echo "Config: $CONFIG_FILE"
echo "CSV Input: $KPM_CSV_PATH"
echo "Stream Mode: $STREAM_MODE"
echo ""
echo "Press Ctrl+C to stop..."
echo ""

# Run the drift detection xApp
$CMD

echo ""
echo "Drift Detection xApp stopped."

