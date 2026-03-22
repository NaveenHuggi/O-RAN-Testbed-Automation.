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

APTVARS="NEEDRESTART_MODE=l NEEDRESTART_SUSPEND=1 DEBIAN_FRONTEND=noninteractive"
if ! command -v realpath &>/dev/null; then
    echo "Package \"coreutils\" not found, installing..."
    sudo env $APTVARS apt-get install -y coreutils
fi

SCRIPT_DIR=$(dirname "$(realpath "$0")")
cd "$SCRIPT_DIR"

# Default number of UEs to start
NUM_UES=5

# Parse arguments
if [ $# -gt 0 ]; then
    if [[ $1 =~ ^[0-9]+$ ]] && [ $1 -ge 1 ]; then
        NUM_UES=$1
    else
        echo "Usage: $0 [NUMBER_OF_UES]"
        echo "  NUMBER_OF_UES: Number of UEs to start (default: 5, minimum: 1)"
        exit 1
    fi
fi

echo "Starting $NUM_UES User Equipment(s)..."

# Check if UE 1 configuration exists (required for other UEs)
if [ ! -f "configs/ue1.conf" ]; then
    echo "Configuration was not found for OAI UE 1. Please run ./generate_configurations.sh first."
    exit 1
fi

# Generate configurations for UEs that don't exist yet
echo "Checking configurations for UEs 1-$NUM_UES..."
for i in $(seq 1 $NUM_UES); do
    if [ ! -f "configs/ue${i}.conf" ]; then
        echo "Generating configuration for UE $i..."
        ./generate_configurations.sh $i
    fi
done

# Start each UE
FAILED_UES=()
SUCCESSFUL_UES=()

for i in $(seq 1 $NUM_UES); do
    echo
    echo "Starting UE $i..."
    
    # Check if UE is already running
    if ./is_running.sh | grep -q "ue$i"; then
        echo "UE $i is already running, skipping..."
        SUCCESSFUL_UES+=($i)
        continue
    fi
    
    # Start UE in background
    ./run_background.sh $i
    
    # Wait a bit for UE to start
    sleep 2
    
    # Check if UE started successfully
    ATTEMPT=0
    UE_STARTED=false
    while [ $ATTEMPT -lt 60 ]; do
        if ./is_running.sh | grep -q "ue$i"; then
            UE_STARTED=true
            break
        fi
        sleep 0.5
        ATTEMPT=$((ATTEMPT + 1))
    done
    
    if [ "$UE_STARTED" = true ]; then
        echo "UE $i started successfully."
        SUCCESSFUL_UES+=($i)
    else
        echo "Warning: UE $i may not have started properly."
        FAILED_UES+=($i)
    fi
done

echo
echo "=========================================="
echo "Summary:"
echo "  Total UEs requested: $NUM_UES"
echo "  Successfully started: ${#SUCCESSFUL_UES[@]} (${SUCCESSFUL_UES[*]})"
if [ ${#FAILED_UES[@]} -gt 0 ]; then
    echo "  Failed to start: ${#FAILED_UES[@]} (${FAILED_UES[*]})"
    echo "  Check logs in logs/ directory for details."
fi
echo "=========================================="
echo
echo "To check UE status, run: ./is_running.sh"
echo "To view UE logs, run: tail -f logs/ue<N>_stdout.txt"

