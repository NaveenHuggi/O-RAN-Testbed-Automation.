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

SCRIPT_DIR=$(dirname "$(realpath "$0")")
LOG_FILE="$SCRIPT_DIR/RAN_Intelligent_Controllers/Flexible-RIC/additional_scripts/drift_detection_xapp/logs/drift_detection_xapp.log"

echo "=============================================="
echo "Drift Detection xApp Log Viewer"
echo "=============================================="
echo ""
echo "Log file: $LOG_FILE"
echo ""
echo "Press Ctrl+C to stop viewing logs"
echo ""

if [ ! -f "$LOG_FILE" ]; then
    echo "Warning: Log file not found. The drift detection xApp may not be running."
    echo ""
    echo "Waiting for log file to be created..."
    for i in {1..30}; do
        if [ -f "$LOG_FILE" ]; then
            echo "Log file created!"
            break
        fi
        sleep 1
        echo -n "."
    done
    echo ""
    
    if [ ! -f "$LOG_FILE" ]; then
        echo "Error: Log file not created. Make sure the drift detection xApp is running."
        echo "Start it with: ./run_with_grafana_dashboard.sh"
        exit 1
    fi
fi

# Check if drift detection xApp is running
if ! pgrep -f "run_drift_detection_xapp.py" >/dev/null; then
    echo "Warning: Drift Detection xApp process not found. It may have stopped."
    echo "Starting to view logs anyway..."
    echo ""
fi

# Tail the log file with colors for better readability
tail -f "$LOG_FILE" 2>/dev/null || cat "$LOG_FILE"

