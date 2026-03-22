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

set -euo pipefail

APTVARS="NEEDRESTART_MODE=l NEEDRESTART_SUSPEND=1 DEBIAN_FRONTEND=noninteractive"

if ! command -v realpath &>/dev/null; then
    echo "Package \"coreutils\" not found, installing..."
    sudo env $APTVARS apt-get install -y coreutils
fi

CURRENT_DIR=$(pwd)
SCRIPT_DIR=$(dirname "$(realpath "$0")")
PARENT_DIR=$(dirname "$SCRIPT_DIR")
cd "$PARENT_DIR"

LOG_DIR="logs"
CONFIG_FILE="configs/ue1.conf"

if [ ! -f "$CONFIG_FILE" ]; then
    echo "Configuration was not found for OAI UE 1. Please run ./generate_configurations.sh first."
    exit 1
fi

DN_CONTAINER="dn_internet"
USING_5GDEPLOY=false
CORE_SEND_METHOD="host" # host | docker | nsenter
DOCKER_IPERF_BIN=""
HOST_IPERF_BIN=""
STOP_FLAG_FILE="/tmp/simulate_core_traffic_stop_$$"

if command -v docker >/dev/null 2>&1 && docker ps --format '{{.Names}}' | grep -qw "$DN_CONTAINER"; then
    USING_5GDEPLOY=true
fi

is_stop_requested() {
    [ -f "$STOP_FLAG_FILE" ]
}

request_stop() {
    touch "$STOP_FLAG_FILE" 2>/dev/null || true
}

ensure_host_iperf() {
    if command -v iperf &>/dev/null; then
        HOST_IPERF_BIN="iperf"
        return 0
    fi

    if command -v iperf3 &>/dev/null; then
        HOST_IPERF_BIN="iperf3"
        return 0
    fi

    echo "Package \"iperf\" not found, installing..."
    if ! sudo env $APTVARS apt-get install -y iperf; then
        echo "Failed to install iperf, attempting to install iperf3..."
        if ! sudo env $APTVARS apt-get install -y iperf3; then
            echo "Error: Unable to install iperf or iperf3 on the host."
            return 1
        fi
    fi

    if command -v iperf &>/dev/null; then
        HOST_IPERF_BIN="iperf"
    elif command -v iperf3 &>/dev/null; then
        HOST_IPERF_BIN="iperf3"
    else
        echo "Error: iperf or iperf3 binary not found after installation."
        return 1
    fi
}

try_prepare_docker_iperf() {
    local container="$1"

    if docker exec "$container" sh -c "command -v iperf >/dev/null 2>&1"; then
        DOCKER_IPERF_BIN="iperf"
        CORE_SEND_METHOD="docker"
        return 0
    fi

    if docker exec "$container" sh -c "command -v iperf3 >/dev/null 2>&1"; then
        DOCKER_IPERF_BIN="iperf3"
        CORE_SEND_METHOD="docker"
        return 0
    fi

    echo "Info: iperf not preinstalled in $container, attempting apk add once..."
    if docker exec "$container" apk add --no-cache iperf3 >/dev/null 2>&1; then
        DOCKER_IPERF_BIN="iperf3"
        CORE_SEND_METHOD="docker"
        return 0
    fi

    if docker exec "$container" apk add --no-cache iperf >/dev/null 2>&1; then
        DOCKER_IPERF_BIN="iperf"
        CORE_SEND_METHOD="docker"
        return 0
    fi

    echo "Info: Unable to install iperf inside $container (likely offline). Using nsenter fallback."
    CORE_SEND_METHOD="nsenter"
    return 1
}

require_nsenter() {
    if command -v nsenter &>/dev/null; then
        return 0
    fi

    echo "Package \"util-linux\" (nsenter) not found, installing..."
    sudo env $APTVARS apt-get install -y util-linux
}

run_host_iperf_in_container_ns() {
    local container="$1"
    local ip="$2"
    local bandwidth="$3"
    local duration="$4"

    require_nsenter

    local pid
    pid=$(docker inspect --format '{{.State.Pid}}' "$container" 2>/dev/null)
    if [ -z "$pid" ] || [ "$pid" = "0" ]; then
        echo "Error: Unable to determine PID for container $container."
        return 1
    fi

    sudo nsenter -t "$pid" -n -- $HOST_IPERF_BIN -c $ip -u -i 1 -b $bandwidth -t $duration >/dev/null 2>&1
}

get_running_ues() {
    ./is_running.sh | grep -oE "ue[0-9]+" | grep -oE "[0-9]+" | sort -n | uniq
}

get_pdu_ip() {
    local ue_number=$1
    local log_file="$LOG_DIR/ue${ue_number}_stdout.txt"

    if [ ! -f "$log_file" ]; then
        return 1
    fi

    local ip
    ip=$(grep "Received PDU Session Establishment Accept" "$log_file" 2>/dev/null | cut -d ':' -f2 | xargs | tr -d '\r\n')
    if [ -z "$ip" ]; then
        return 1
    fi

    echo "$ip"
    return 0
}

ue_is_running() {
    local ue_number=$1

    if ip netns list | grep -qw "ue$ue_number"; then
        return 0
    fi

    if pgrep -af "nr-uesoftmodem" | grep -q "configs/ue${ue_number}\.conf"; then
        return 0
    fi

    return 1
}

generate_random_bandwidth() {
    local units=("K" "M")
    local unit=${units[$RANDOM % ${#units[@]}]}
    local value
    
    # 20% chance of high-intensity spike to trigger SDU buffer overflow
    local spike_chance=$((RANDOM % 100))
    if [ $spike_chance -lt 20 ]; then
        # High intensity spike: 80M-100M
        value=$((RANDOM % 21 + 80))
        unit="M"
    else
        case "$unit" in
            "K")
                value=$((RANDOM % 900 + 100)) # 100K - 999K
                ;;
            "M")
                value=$((RANDOM % 50 + 1))    # 1M - 50M (increased from 20M)
                ;;
        esac
    fi

    echo "${value}${unit}"
}

generate_random_duration() {
    echo $((RANDOM % 15 + 5)) # 5 - 19 seconds
}

generate_random_pause() {
    echo $((RANDOM % 10 + 3)) # 3 - 12 seconds pause between traffic bursts
}

prepare_core_sender() {
    if [ "$USING_5GDEPLOY" = true ]; then
        if ! try_prepare_docker_iperf "$DN_CONTAINER"; then
            if ! ensure_host_iperf; then
                return 1
            fi
            CORE_SEND_METHOD="nsenter"
        fi
    else
        if ! ensure_host_iperf; then
            return 1
        fi
        CORE_SEND_METHOD="host"
    fi

    if [ "$CORE_SEND_METHOD" = "nsenter" ]; then
        if ! ensure_host_iperf; then
            return 1
        fi
    fi

    return 0
}

run_traffic_once() {
    local ue_id=$1
    local ip=$2
    local bw=$3
    local dur=$4

    case "$CORE_SEND_METHOD" in
        docker)
            docker exec -i "$DN_CONTAINER" $DOCKER_IPERF_BIN -c $ip -u -i 1 -b $bw -t $dur >/dev/null 2>&1
            ;;
        nsenter)
            run_host_iperf_in_container_ns "$DN_CONTAINER" "$ip" "$bw" "$dur"
            ;;
        host|*)
            $HOST_IPERF_BIN -c $ip -u -i 1 -b $bw -t $dur >/dev/null 2>&1
            ;;
    esac
}

traffic_worker() {
    local ue_number=$1
    local target_ip=$2

    echo "[UE $ue_number] Variable traffic worker started (target $target_ip)"

    while ! is_stop_requested; do
        if ! ue_is_running "$ue_number"; then
            echo "[UE $ue_number] UE is no longer running. Stopping traffic worker."
            break
        fi

        local bw
        local dur

        bw=$(generate_random_bandwidth)
        dur=$(generate_random_duration)

        echo "[UE $ue_number] Sending $bw for ${dur}s"

        if is_stop_requested; then
            break
        fi

        # Run traffic in background so we can check stop flag during execution
        run_traffic_once "$ue_number" "$target_ip" "$bw" "$dur" &
        local iperf_pid=$!

        # Wait for iperf but check stop flag periodically
        while kill -0 "$iperf_pid" 2>/dev/null; do
            if is_stop_requested; then
                kill "$iperf_pid" 2>/dev/null || true
                break
            fi
            sleep 0.5
        done
        wait "$iperf_pid" 2>/dev/null || true

        if is_stop_requested; then
            break
        fi

        # Random pause between traffic bursts
        local pause_dur
        pause_dur=$(generate_random_pause)
        echo "[UE $ue_number] Pausing traffic generation for ${pause_dur}s"

        local pause_elapsed=0
        while [ $pause_elapsed -lt $pause_dur ] && ! is_stop_requested; do
            sleep 1
            pause_elapsed=$((pause_elapsed + 1))
        done

        if is_stop_requested; then
            break
        fi
    done

    if is_stop_requested; then
        echo "[UE $ue_number] Traffic worker stopped due to script shutdown."
    fi
}

cleanup() {
    if is_stop_requested; then
        return
    fi

    request_stop

    echo ""
    echo "Stopping variable traffic workers..."
    
    # Kill all workers immediately (force kill if needed)
    for pid in "${WORKER_PIDS[@]:-}"; do
        kill "$pid" 2>/dev/null || true
        sleep 0.1
        if kill -0 "$pid" 2>/dev/null; then
            kill -9 "$pid" 2>/dev/null || true
        fi
    done
    
    # Kill monitor
    if [ -n "${MONITOR_PID:-}" ]; then
        kill "$MONITOR_PID" 2>/dev/null || true
    fi

    # Aggressively kill all iperf processes (including ones from newly added UEs)
    if [ "$CORE_SEND_METHOD" = "docker" ]; then
        docker exec "$DN_CONTAINER" pkill -9 -f iperf 2>/dev/null || true
        docker exec "$DN_CONTAINER" pkill -9 -f iperf3 2>/dev/null || true
    else
        if [ -n "${HOST_IPERF_BIN:-}" ]; then
            pkill -9 -f "$HOST_IPERF_BIN -c" 2>/dev/null || true
        fi
        # Also kill any iperf/iperf3 processes that might be running
        pkill -9 -f "iperf.*-c" 2>/dev/null || true
        pkill -9 -f "iperf3.*-c" 2>/dev/null || true
    fi

    # Kill any iperf processes in UE namespaces
    for ue_num in $(get_running_ues 2>/dev/null || true); do
        if ip netns list | grep -qw "ue$ue_num"; then
            sudo ip netns exec "ue$ue_num" pkill -9 -f iperf 2>/dev/null || true
            sudo ip netns exec "ue$ue_num" pkill -9 -f iperf3 2>/dev/null || true
        fi
    done

    # Clean up stop flag
    rm -f "$STOP_FLAG_FILE" 2>/dev/null || true

    echo "All traffic stopped."
    exit 0
}

cleanup_on_exit() {
    request_stop
    for pid in "${WORKER_PIDS[@]:-}"; do
        kill "$pid" 2>/dev/null || true
    done
    if [ -n "${MONITOR_PID:-}" ]; then
        kill "$MONITOR_PID" 2>/dev/null || true
    fi
    
    # Kill any remaining iperf processes
    if [ "$CORE_SEND_METHOD" = "docker" ]; then
        docker exec "$DN_CONTAINER" pkill -9 -f iperf 2>/dev/null || true
        docker exec "$DN_CONTAINER" pkill -9 -f iperf3 2>/dev/null || true
    else
        pkill -9 -f "iperf.*-c" 2>/dev/null || true
        pkill -9 -f "iperf3.*-c" 2>/dev/null || true
    fi
    
    rm -f "$STOP_FLAG_FILE" 2>/dev/null || true
}

echo "=============================================="
echo "Random Core-to-UE Traffic Generator"
echo "=============================================="
echo "Mode: Continuous, variable bandwidth, per-UE randomized bursts"
echo "LCID4 visibility: traffic starts immediately and stops on Ctrl+C"
echo "=============================================="

UE_LIST=($(get_running_ues))
if [ ${#UE_LIST[@]} -eq 0 ]; then
    echo "Error: No running UEs found. Start UEs before running this script."
    exit 1
fi

if ! prepare_core_sender; then
    echo "Error: Unable to prepare iperf sender."
    exit 1
fi

declare -A WORKER_PIDS=()
MONITOR_PID=""

start_worker_for_ue() {
    local ue_id=$1

    if is_stop_requested; then
        return 1
    fi

    if [ -n "${WORKER_PIDS[$ue_id]:-}" ]; then
        if kill -0 "${WORKER_PIDS[$ue_id]}" 2>/dev/null; then
            return 0
        else
            unset WORKER_PIDS[$ue_id]
        fi
    fi

    PDU_IP=$(get_pdu_ip "$ue_id" || true)
    if [ -z "$PDU_IP" ]; then
        return 1
    fi

    traffic_worker "$ue_id" "$PDU_IP" &
    WORKER_PIDS[$ue_id]=$!
}

monitor_ues() {
    while ! is_stop_requested; do
        mapfile -t CURRENT_UES < <(get_running_ues)
        if [ ${#CURRENT_UES[@]} -eq 0 ]; then
            sleep 3
            continue
        fi

        for UE_ID in "${CURRENT_UES[@]}"; do
            if is_stop_requested; then
                break
            fi
            start_worker_for_ue "$UE_ID" || true
        done

        sleep 3
    done
}

for UE_ID in "${UE_LIST[@]}"; do
    start_worker_for_ue "$UE_ID" || true
done

trap cleanup INT TERM
trap cleanup_on_exit EXIT

monitor_ues &
MONITOR_PID=$!

wait "$MONITOR_PID"

