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
PARENT_DIR=$(dirname "$SCRIPT_DIR")
cd "$PARENT_DIR"

# Default values
UE_LIST=""
TRAFFIC_MODE="variable"  # variable, constant, burst, random
DURATION=300  # 5 minutes default
MIN_BANDWIDTH="100K"
MAX_BANDWIDTH="10M"
BURST_INTERVAL=10  # seconds between bursts
BURST_DURATION=5   # seconds per burst

# Parse arguments
show_usage() {
    echo "Usage: $0 [OPTIONS]"
    echo ""
    echo "Generate variable userplane traffic from multiple UEs to create LCID4 activity in gNB logs"
    echo ""
    echo "Options:"
    echo "  -u, --ues UE_LIST          Comma-separated list of UE numbers (e.g., 1,2,3,4,5)"
    echo "                              Default: All running UEs"
    echo "  -m, --mode MODE            Traffic mode: variable, constant, burst, random (default: variable)"
    echo "  -d, --duration SECONDS     Total duration in seconds (default: 300)"
    echo "  -b, --min-bandwidth RATE   Minimum bandwidth (e.g., 100K, 1M) (default: 100K)"
    echo "  -B, --max-bandwidth RATE   Maximum bandwidth (e.g., 1M, 10M) (default: 10M)"
    echo "  -i, --burst-interval SEC   Interval between bursts in seconds (default: 10)"
    echo "  -t, --burst-duration SEC   Duration of each burst in seconds (default: 5)"
    echo "  -c, --continuous           Run traffic continuously (overrides duration)"
    echo "  -h, --help                 Show this help message"
    echo ""
    echo "Examples:"
    echo "  $0 -u 1,2,3,4,5 -m variable -d 600"
    echo "  $0 -u 1,2,3 -m burst -i 5 -t 3 -d 300"
    echo "  $0 -u 1,2,3,4,5 -m random -c"
    echo ""
}

CONTINUOUS=false

while [[ $# -gt 0 ]]; do
    case $1 in
        -u|--ues)
            UE_LIST="$2"
            shift 2
            ;;
        -m|--mode)
            TRAFFIC_MODE="$2"
            shift 2
            ;;
        -d|--duration)
            DURATION="$2"
            shift 2
            ;;
        -b|--min-bandwidth)
            MIN_BANDWIDTH="$2"
            shift 2
            ;;
        -B|--max-bandwidth)
            MAX_BANDWIDTH="$2"
            shift 2
            ;;
        -i|--burst-interval)
            BURST_INTERVAL="$2"
            shift 2
            ;;
        -t|--burst-duration)
            BURST_DURATION="$2"
            shift 2
            ;;
        -c|--continuous)
            CONTINUOUS=true
            shift
            ;;
        -h|--help)
            show_usage
            exit 0
            ;;
        *)
            echo "Unknown option: $1"
            show_usage
            exit 1
            ;;
    esac
done

# Validate traffic mode
case $TRAFFIC_MODE in
    variable|constant|burst|random)
        ;;
    *)
        echo "Error: Invalid traffic mode: $TRAFFIC_MODE"
        echo "Valid modes: variable, constant, burst, random"
        exit 1
        ;;
esac

# Remove the CIDR suffix from an IP address
remove_cidr_suffix() {
    local IP=$1
    echo ${IP%/*}
}

# Get list of running UEs
get_running_ues() {
    if [ -z "$UE_LIST" ]; then
        # Get all running UEs from is_running.sh output
        ./is_running.sh | grep -oP "ue\d+" | grep -oP "\d+" | sort -n | uniq
    else
        # Parse comma-separated list
        echo "$UE_LIST" | tr ',' '\n' | tr -d ' ' | sort -n | uniq
    fi
}

# Check if UE is running and get its PDU session IP
get_ue_pdu_ip() {
    local UE_NUM=$1
    local LOG_FILE="logs/ue${UE_NUM}_stdout.txt"
    
    if [ ! -f "$LOG_FILE" ]; then
        return 1
    fi
    
    local PDU_IP=$(grep "Received PDU Session Establishment Accept" "$LOG_FILE" 2>/dev/null | \
                   cut -d ':' -f2 | xargs | tr -d '\r\n')
    
    if [ -z "$PDU_IP" ]; then
        return 1
    fi
    
    echo "$PDU_IP"
    return 0
}

# Get core IP
get_core_ip() {
    local CORE_IP=$(ip route | grep ogstun | cut -d ' ' -f 9 | xargs)
    
    if [ -z "$CORE_IP" ]; then
        # Try 5GDeploy method
        local UE_NAMESPACE="ue1"
        if ip netns list | grep -q "$UE_NAMESPACE"; then
            local SUBNET=$(sudo ip netns exec "$UE_NAMESPACE" ip route | \
                          awk "/oaitun_ue1/ {print \$1}" | head -1)
            if [ -n "$SUBNET" ]; then
                CORE_IP=$(remove_cidr_suffix "$SUBNET")
            fi
        fi
    fi
    
    echo "$CORE_IP"
}

# Generate variable bandwidth
generate_bandwidth() {
    local MIN=$1
    local MAX=$2
    local MIN_VAL=$(echo $MIN | sed 's/[^0-9]//g')
    local MAX_VAL=$(echo $MAX | sed 's/[^0-9]//g')
    local MIN_UNIT=$(echo $MIN | sed 's/[0-9]//g' | tr 'a-z' 'A-Z')
    local MAX_UNIT=$(echo $MAX | sed 's/[0-9]//g' | tr 'a-z' 'A-Z')
    
    # Convert to bytes for calculation (simplified)
    local RANDOM_VAL=$((RANDOM % (MAX_VAL - MIN_VAL + 1) + MIN_VAL))
    
    # Use the unit from MAX (assuming same units)
    echo "${RANDOM_VAL}${MAX_UNIT}"
}

# Generate traffic for a single UE (runs in background)
generate_traffic_ue() {
    local UE_NUM=$1
    local MODE=$2
    local DUR=$3
    local MIN_BW=$4
    local MAX_BW=$5
    local BURST_INT=$6
    local BURST_DUR=$7
    local CONT=$8
    
    local UE_NAMESPACE="ue$UE_NUM"
    local PDU_IP=$(get_ue_pdu_ip $UE_NUM)
    local CORE_IP=$(get_core_ip)
    
    if [ -z "$PDU_IP" ]; then
        echo "[UE $UE_NUM] Error: UE is not connected (no PDU session IP found)" >&2
        return 1
    fi
    
    if [ -z "$CORE_IP" ]; then
        echo "[UE $UE_NUM] Error: Could not determine core IP address" >&2
        return 1
    fi
    
    echo "[UE $UE_NUM] Starting traffic generation (Mode: $MODE, PDU IP: $PDU_IP, Core IP: $CORE_IP)"
    
    case $MODE in
        variable)
            # Variable bandwidth - changes every 10 seconds
            local ELAPSED=0
            local START_TIME=$(date +%s)
            while [ $CONT = true ] || [ $ELAPSED -lt $DUR ]; do
                local BW=$(generate_bandwidth $MIN_BW $MAX_BW)
                local INTERVAL=10
                local RUN_DUR
                
                if [ $CONT = true ]; then
                    RUN_DUR=$INTERVAL
                else
                    RUN_DUR=$((DUR - ELAPSED < INTERVAL ? DUR - ELAPSED : INTERVAL))
                    if [ $RUN_DUR -le 0 ]; then
                        break
                    fi
                fi
                
                echo "[UE $UE_NUM] Traffic: $BW for ${RUN_DUR}s"
                sudo ip netns exec $UE_NAMESPACE iperf -c $CORE_IP -u -b $BW -t $RUN_DUR >/dev/null 2>&1
                
                ELAPSED=$(($(date +%s) - START_TIME))
            done
            ;;
        constant)
            # Constant bandwidth
            local BW=$MAX_BW
            if [ $CONT = true ]; then
                echo "[UE $UE_NUM] Constant traffic at $BW (continuous)"
                sudo ip netns exec $UE_NAMESPACE iperf -c $CORE_IP -u -b $BW >/dev/null 2>&1
            else
                echo "[UE $UE_NUM] Constant traffic at $BW for ${DUR}s"
                sudo ip netns exec $UE_NAMESPACE iperf -c $CORE_IP -u -b $BW -t $DUR >/dev/null 2>&1
            fi
            ;;
        burst)
            # Burst traffic - on/off pattern
            local ELAPSED=0
            local START_TIME=$(date +%s)
            while [ $CONT = true ] || [ $ELAPSED -lt $DUR ]; do
                local BW=$(generate_bandwidth $MIN_BW $MAX_BW)
                
                # Burst on
                echo "[UE $UE_NUM] Burst ON: $BW for ${BURST_DUR}s"
                sudo ip netns exec $UE_NAMESPACE iperf -c $CORE_IP -u -b $BW -t $BURST_DUR >/dev/null 2>&1
                
                ELAPSED=$(($(date +%s) - START_TIME))
                
                if [ $CONT = false ] && [ $ELAPSED -ge $DUR ]; then
                    break
                fi
                
                # Burst off
                echo "[UE $UE_NUM] Burst OFF for ${BURST_INT}s"
                sleep $BURST_INT
                ELAPSED=$(($(date +%s) - START_TIME))
            done
            ;;
        random)
            # Random traffic pattern
            local ELAPSED=0
            local START_TIME=$(date +%s)
            while [ $CONT = true ] || [ $ELAPSED -lt $DUR ]; do
                local BW=$(generate_bandwidth $MIN_BW $MAX_BW)
                local RAND_DUR=$((RANDOM % 20 + 5))  # 5-25 seconds
                local RUN_DUR
                
                if [ $CONT = true ]; then
                    RUN_DUR=$RAND_DUR
                else
                    RUN_DUR=$((DUR - ELAPSED < RAND_DUR ? DUR - ELAPSED : RAND_DUR))
                    if [ $RUN_DUR -le 0 ]; then
                        break
                    fi
                fi
                
                echo "[UE $UE_NUM] Random: $BW for ${RUN_DUR}s"
                sudo ip netns exec $UE_NAMESPACE iperf -c $CORE_IP -u -b $BW -t $RUN_DUR >/dev/null 2>&1
                
                ELAPSED=$(($(date +%s) - START_TIME))
                
                # Random pause
                if [ $CONT = true ] || [ $ELAPSED -lt $DUR ]; then
                    local RAND_PAUSE=$((RANDOM % 5 + 1))  # 1-5 seconds
                    sleep $RAND_PAUSE
                    ELAPSED=$(($(date +%s) - START_TIME))
                fi
            done
            ;;
    esac
    
    echo "[UE $UE_NUM] Traffic generation completed"
}

# Main execution
if [ ! -f "configs/ue1.conf" ]; then
    echo "Error: Configuration was not found for OAI UE 1. Please run ./generate_configurations.sh first."
    exit 1
fi

# Check if iperf is installed
if ! command -v iperf &>/dev/null; then
    echo "Package \"iperf\" not found, installing..."
    sudo env $APTVARS apt-get install -y iperf
fi

# Get running UEs
RUNNING_UES=($(get_running_ues))

if [ ${#RUNNING_UES[@]} -eq 0 ]; then
    echo "Error: No UEs are running. Please start UEs first."
    exit 1
fi

# Get core IP once for the script
CORE_IP=$(get_core_ip)

echo "=========================================="
echo "Variable Traffic Generation"
echo "=========================================="
echo "UEs: ${RUNNING_UES[*]}"
echo "Mode: $TRAFFIC_MODE"
echo "Duration: $([ "$CONTINUOUS" = true ] && echo "Continuous" || echo "${DURATION}s")"
echo "Bandwidth range: $MIN_BANDWIDTH - $MAX_BANDWIDTH"
if [ "$TRAFFIC_MODE" = "burst" ]; then
    echo "Burst: ${BURST_DURATION}s ON / ${BURST_INTERVAL}s OFF"
fi
echo "=========================================="
echo ""

# Start traffic generation for each UE in background
PIDS=()
UE_NAMES=()

for UE_NUM in "${RUNNING_UES[@]}"; do
    # Check if UE namespace exists
    if ! ip netns list | grep -q "ue$UE_NUM"; then
        echo "Warning: UE $UE_NUM namespace not found, skipping..."
        continue
    fi
    
    # Start traffic generation in background
    (
        generate_traffic_ue $UE_NUM $TRAFFIC_MODE $DURATION $MIN_BANDWIDTH $MAX_BANDWIDTH \
                            $BURST_INTERVAL $BURST_DURATION $CONTINUOUS
    ) &
    PIDS+=($!)
    UE_NAMES+=("ue$UE_NUM")
    
    # Stagger start times slightly to avoid synchronization
    sleep 0.5
done

if [ ${#PIDS[@]} -eq 0 ]; then
    echo "Error: No UEs were started for traffic generation"
    exit 1
fi

echo ""
echo "=========================================="
echo "Traffic generation started for ${#PIDS[@]} UE(s): ${UE_NAMES[*]}"
echo "=========================================="
echo ""
echo "Monitor gNB logs for LCID4 activity:"
echo "  tail -f ../Next_Generation_Node_B/logs/gnb_stdout.txt | grep 'LCID 4'"
echo ""
echo "Or filter by UE ID:"
echo "  tail -f ../Next_Generation_Node_B/logs/gnb_stdout.txt | grep -E 'LCID 4|UE.*LCID'"
echo ""
echo "Press Ctrl+C to stop all traffic generation..."
echo ""

# Function to cleanup on exit
cleanup() {
    echo ""
    echo "Stopping traffic generation for all UEs..."
    # Kill all iperf processes in UE namespaces
    for UE_NUM in "${RUNNING_UES[@]}"; do
        if ip netns list | grep -q "ue$UE_NUM"; then
            sudo ip netns exec ue$UE_NUM pkill -f iperf 2>/dev/null || true
        fi
    done
    # Kill background traffic generation processes
    kill ${PIDS[@]} 2>/dev/null || true
    wait ${PIDS[@]} 2>/dev/null || true
    echo "Traffic generation stopped"
    exit
}

trap cleanup INT TERM

# Wait for all background processes
wait ${PIDS[@]}

echo ""
echo "Traffic generation completed for all UEs"

