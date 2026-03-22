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
cd "$SCRIPT_DIR"

# Store PID of sudo refresh process if started
SUDO_REFRESH_PID=""

# Check sudo access and refresh sudo timeout if needed
echo "Checking sudo access..."
if ! sudo -n true 2>/dev/null; then
    # Check if we're in an interactive terminal
    if [ -t 0 ]; then
        echo "Sudo password required. Please enter your password to continue..."
        sudo -v
        if [ $? -ne 0 ]; then
            echo "Error: Failed to authenticate with sudo. Exiting."
            exit 1
        fi
        # Start sudo refresh process to keep sudo active
        if [ -f "$SCRIPT_DIR/Next_Generation_Node_B/install_scripts/start_sudo_refresh.sh" ]; then
            "$SCRIPT_DIR/Next_Generation_Node_B/install_scripts/start_sudo_refresh.sh"
            # Try to get the PID of the sudo refresh process
            sleep 1
            SUDO_REFRESH_PID=$(pgrep -f "sudo_stay_validated.sh" | head -n 1)
        fi
    else
        echo "Error: Sudo password required but no terminal is available for input."
        echo "Please either:"
        echo "  1. Run this script in an interactive terminal, or"
        echo "  2. Configure passwordless sudo for your user"
        echo ""
        echo "To configure passwordless sudo, run:"
        echo "  sudo visudo"
        echo "And add this line (replace 'open5gs' with your username):"
        echo "  open5gs ALL=(ALL) NOPASSWD: ALL"
        exit 1
    fi
else
    echo "Sudo access confirmed (passwordless sudo configured)."
fi

# Upon exit, gracefully stop all components and fix console in case it breaks
trap 'trap - EXIT SIGINT SIGTERM; echo "#################################  STOPPING... #################################"; [ -n "$SUDO_REFRESH_PID" ] && kill "$SUDO_REFRESH_PID" 2>/dev/null || true; pkill -f "sudo_stay_validated.sh" 2>/dev/null || true; pkill -f "drift_detector_xapp.py" 2>/dev/null || true; "$SCRIPT_DIR/RAN_Intelligent_Controllers/Flexible-RIC/additional_scripts/./stop_grafana_and_python_server.sh"; "$SCRIPT_DIR/./stop.sh"; stty sane 2>/dev/null || true; exit' EXIT SIGINT SIGTERM

echo "Running 5G Core components..."
cd 5G_Core_Network
./run.sh
cd ..

echo
echo "Running FlexRIC..."
cd RAN_Intelligent_Controllers/Flexible-RIC
./run_background.sh
if $(./is_running.sh | grep -q "NOT_RUNNING"); then
    echo "Error starting FlexRIC."
    exit 1
fi
cd ../..

echo
echo -n "Waiting for AMF to be ready"
attempt=0
while ! ./5G_Core_Network/is_amf_ready.sh | grep -q "true"; do
    echo -n "."
    sleep 0.5
    attempt=$((attempt + 1))
    if [ $attempt -ge 120 ]; then
        echo "5G Core components did not start after 60 seconds, exiting..."
        exit 1
    fi
done
echo -e "\nAMF is ready."

echo
echo "Running gNodeB..."
cd Next_Generation_Node_B
./run_background.sh

echo -en "\nWaiting for gNodeB to be ready"
ATTEMPT=0
while [ ! -f logs/gnb_stdout.txt ] || ! grep -q "TYPE <CTRL-C> TO TERMINATE" logs/gnb_stdout.txt; do
    echo -n "."
    sleep 0.5
    ATTEMPT=$((ATTEMPT + 1))
    if [ $ATTEMPT -ge 120 ]; then
        echo "gNodeB did not start after 60 seconds, exiting..."
        exit 1
    fi
    if grep -q "TYPE <CTRL-C> TO TERMINATE" logs/gnb_stdout.txt; then
        break
    elif $(./is_running.sh | grep -q "NOT_RUNNING"); then
        echo "Error starting gNodeB. Check logs/gnb_stdout.txt for more information."
        exit 1
    fi
done
echo -e "\ngNodeB is ready."
cd ..

echo
echo "Running User Equipment..."
cd User_Equipment
./run_background.sh

echo -en "\nWaiting for UE to be ready"
ATTEMPT=0
while [ ! -f logs/ue1_stdout.txt ] || ! grep -q "TYPE <CTRL-C> TO TERMINATE" logs/ue1_stdout.txt; do
    echo -n "."
    sleep 0.5
    ATTEMPT=$((ATTEMPT + 1))
    if [ $ATTEMPT -ge 120 ]; then
        echo "UE did not start after 60 seconds, exiting..."
        exit 1
    fi
    if grep -q "State = NR_RRC_CONNECTED" logs/ue1_stdout.txt; then
        break
    elif $(./is_running.sh | grep -q "NOT_RUNNING"); then
        echo "Error starting UE. Check logs/ue1_stdout.txt for more information."
        exit 1
    fi
done
echo -e "\nUE is ready."
cd ..

echo
echo "Running FlexRIC..."
cd RAN_Intelligent_Controllers/Flexible-RIC/additional_scripts

# Send metrics to CSV (Grafana dashboard provided)
echo "Waiting 30 seconds for E2 node setup..."
sleep 30
./start_grafana_with_csv_xapp_kpm_moni.sh

# Send metrics to InfluxDB (Grafana dashboard not provided)
#./_start_grafana_with_influxdb_xapp_kpm_moni.sh

echo
echo "Waiting for KPM metrics CSV to be created..."
KPM_CSV_PATH="$SCRIPT_DIR/RAN_Intelligent_Controllers/Flexible-RIC/logs/KPI_Metrics.csv"
for i in {1..30}; do
    if [ -f "$KPM_CSV_PATH" ] && [ -s "$KPM_CSV_PATH" ]; then
        echo "KPM Metrics CSV file created: $KPM_CSV_PATH"
        break
    fi
    sleep 1
    echo -n "."
done
echo ""

echo
echo "Starting ML-Based Drift Detection xApp..."
cd drift_detection
if [ -f "models/kpi_predictor_cumulative.pkl" ]; then
    ./start_drift_detector.sh
    DRIFT_DETECTOR_STARTED=1
    echo "✓ Drift Detection xApp started successfully"
else
    echo "⚠ Skipping drift detection (model not trained)"
    echo "  To enable: cd drift_detection && .venv/bin/python3 model_trainer.py"
    DRIFT_DETECTOR_STARTED=0
fi
cd ..

cd "$SCRIPT_DIR"

echo ""
echo "################################################################################"
echo "# All components running. Press Ctrl+C to stop all components."
echo "################################################################################"
echo ""
echo "Grafana Dashboard: http://localhost:3000/dashboards"
echo "  Username: admin"
echo "  Password: admin"
echo ""
if [ "$DRIFT_DETECTOR_STARTED" -eq 1 ]; then
    echo "Drift Detection: ACTIVE"
    echo "  Monitor logs: tail -f RAN_Intelligent_Controllers/Flexible-RIC/additional_scripts/drift_detection/logs/drift_detector.log"
    echo "  Drift events: tail -f RAN_Intelligent_Controllers/Flexible-RIC/additional_scripts/drift_detection/logs/drift_events.csv"
    echo "  RIC actions: tail -f RAN_Intelligent_Controllers/Flexible-RIC/additional_scripts/drift_detection/logs/ric_actions.csv"
else
    echo "Drift Detection: DISABLED (model not trained)"
fi
echo ""
echo "Press Ctrl+C to stop all components..."
echo ""

# Wait indefinitely (until Ctrl+C or signal)
tail -f /dev/null
