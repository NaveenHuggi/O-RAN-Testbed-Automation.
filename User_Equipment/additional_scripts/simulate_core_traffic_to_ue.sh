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

CURRENT_DIR=$(pwd)
SCRIPT_DIR=$(dirname "$(realpath "$0")")
PARENT_DIR=$(dirname "$SCRIPT_DIR")
cd "$PARENT_DIR"

UE_NUMBER=$1
BANDWIDTH=${2:-1M}
DURATION=${3:-60}

if [[ -z "$UE_NUMBER" ]]; then
    echo "Error: No UE number provided."
    echo "Usage: $0 <UE_NUMBER> [BANDWIDTH] [DURATION]"
    echo "       BANDWIDTH is optional and can be specified in units [k, K, m, M, g, G]. Default is 1M."
    echo "       DURATION is optional and specifies the duration in seconds. Default is 60."
    exit 1
fi

if ! [[ $UE_NUMBER =~ ^[0-9]+$ ]]; then
    echo "Error: UE number must be a number."
    exit 1
fi

if [ $UE_NUMBER -lt 1 ]; then
    echo "Error: UE number must be greater than or equal to 1."
    exit 1
fi

if ! [[ $BANDWIDTH =~ ^[0-9]+[kmgKMG]$ ]]; then
    echo "Error: BANDWIDTH must be a number followed by a unit [k, K, m, M, g, G]."
    exit 1
fi

if ! [[ $DURATION =~ ^[0-9]+$ ]]; then
    echo "Error: DURATION must be a positive integer."
    exit 1
fi

if [ $DURATION -lt 1 ]; then
    echo "Error: DURATION must be greater than or equal to 1."
    exit 1
fi

if [ ! -f "configs/ue1.conf" ]; then
    echo "Configuration was not found for OAI UE 1. Please run ./generate_configurations.sh first."
    exit 1
fi

# Check if docker is accessible from the current user, and if not, repair its permissions
if [ -z "$FIXED_DOCKER_PERMS" ]; then
    if ! OUTPUT=$(docker info 2>&1); then
        if echo "$OUTPUT" | grep -qiE 'permission denied|cannot connect to the docker daemon'; then
            echo "Docker permissions will repair on reboot."
            sudo groupadd -f docker
            if [ -n "$SUDO_USER" ]; then
                sudo usermod -aG docker "${SUDO_USER:-root}"
            else
                sudo usermod -aG docker "${USER:-root}"
            fi
            # Rather than requiring a reboot to apply docker permissions, set the docker group and re-run the parent script
            export FIXED_DOCKER_PERMS=1
            if ! command -v sg &>/dev/null; then
                echo
                echo "WARNING: Could not find set group (sg) command, docker may fail without sudo until the system reboots."
                echo
            else
                exec sg docker -c "$(printf '%q ' "$CURRENT_DIR/$0" "$@")"
            fi
        fi
    fi
fi

LOG_FILE="logs/ue${UE_NUMBER}_stdout.txt"
PDU_SESSION_IP=$(cat $LOG_FILE | grep "Received PDU Session Establishment Accept" | cut -d ':' -f2 | xargs | tr -d '\r\n')

if [ -z "$PDU_SESSION_IP" ]; then
    echo "Error: Unable to find PDU Session IP from the log file $LOG_FILE."
    exit 1
fi

echo "Successfully found PDU Session IP: $PDU_SESSION_IP"

if command -v docker >/dev/null 2>&1 && docker ps --format '{{.Names}}' | grep -qw dn_internet; then
    USING_5GDEPLOY=true
else
    USING_5GDEPLOY=false
fi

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

ensure_docker_iperf() {
    local container="$1"

    if docker exec "$container" sh -c "command -v iperf >/dev/null 2>&1"; then
        DOCKER_IPERF_BIN="iperf"
        return 0
    fi

    if docker exec "$container" sh -c "command -v iperf3 >/dev/null 2>&1"; then
        DOCKER_IPERF_BIN="iperf3"
        return 0
    fi

    echo "Installing iperf3 inside container $container..."
    if ! docker exec "$container" apk add --no-cache iperf3; then
        echo "Failed to install iperf3, attempting iperf..."
        if ! docker exec "$container" apk add --no-cache iperf; then
            echo "Error: Unable to install iperf or iperf3 inside container $container."
            return 1
        fi
    fi

    if docker exec "$container" sh -c "command -v iperf >/dev/null 2>&1"; then
        DOCKER_IPERF_BIN="iperf"
    elif docker exec "$container" sh -c "command -v iperf3 >/dev/null 2>&1"; then
        DOCKER_IPERF_BIN="iperf3"
    else
        echo "Error: iperf or iperf3 binary not found inside container $container after installation."
        return 1
    fi
}

run_host_iperf_in_container_ns() {
    local container="$1"
    local pid

    if ! command -v nsenter &>/dev/null; then
        echo "Package \"util-linux\" (nsenter) not found, installing..."
        sudo env $APTVARS apt-get install -y util-linux
    fi

    pid=$(docker inspect --format '{{.State.Pid}}' "$container" 2>/dev/null)
    if [ -z "$pid" ] || [ "$pid" = "0" ]; then
        echo "Error: Unable to determine PID for container $container."
        return 1
    fi

    sudo nsenter -t "$pid" -n -- $HOST_IPERF_BIN -c $PDU_SESSION_IP -u -i 1 -b $BANDWIDTH -t $DURATION
}

if [ "$USING_5GDEPLOY" = true ]; then # 5GDeploy:
    if ensure_docker_iperf "dn_internet"; then
        docker exec -it dn_internet $DOCKER_IPERF_BIN -c $PDU_SESSION_IP -u -i 1 -b $BANDWIDTH -t $DURATION
    else
        echo "Falling back to host iperf executed inside dn_internet network namespace..."
        if ! ensure_host_iperf; then
            exit 1
        fi
        if ! run_host_iperf_in_container_ns "dn_internet"; then
            exit 1
        fi
    fi
else # Open5GS:
    if ! ensure_host_iperf; then
        exit 1
    fi
    $HOST_IPERF_BIN -c $PDU_SESSION_IP -u -i 1 -b $BANDWIDTH -t $DURATION
fi
