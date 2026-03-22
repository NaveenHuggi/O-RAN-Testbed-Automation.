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

LOG_FILE="$SCRIPT_DIR/logs/gnb_stdout.txt"

# Check if log file exists
if [ ! -f "$LOG_FILE" ]; then
    echo "Error: Log file not found at $LOG_FILE"
    echo "Make sure gNodeB is running first."
    exit 1
fi

# Parse arguments
SHOW_ALL=false
UE_FILTER=""

while [[ $# -gt 0 ]]; do
    case $1 in
        -a|--all)
            SHOW_ALL=true
            shift
            ;;
        -u|--ue)
            UE_FILTER="$2"
            shift 2
            ;;
        -h|--help)
            echo "Usage: $0 [OPTIONS]"
            echo ""
            echo "Monitor LCID4 traffic in gNB logs"
            echo ""
            echo "Options:"
            echo "  -a, --all          Show all LCIDs (not just LCID 4)"
            echo "  -u, --ue UE_ID     Filter by specific UE ID (e.g., b329)"
            echo "  -h, --help         Show this help message"
            echo ""
            echo "Examples:"
            echo "  $0                 # Monitor LCID4 traffic only"
            echo "  $0 -a              # Monitor all LCID traffic"
            echo "  $0 -u b329         # Monitor LCID4 traffic for UE b329"
            echo "  $0 -a -u b329      # Monitor all LCIDs for UE b329"
            exit 0
            ;;
        *)
            echo "Unknown option: $1"
            echo "Use -h or --help for usage information"
            exit 1
            ;;
    esac
done

echo "Monitoring gNB logs for LCID4 userplane traffic..."
echo "Log file: $LOG_FILE"
echo ""

if [ "$SHOW_ALL" = true ]; then
    if [ -n "$UE_FILTER" ]; then
        echo "Showing all LCIDs for UE $UE_FILTER"
        echo "----------------------------------------"
        tail -f "$LOG_FILE" | grep --line-buffered "UE $UE_FILTER.*LCID"
    else
        echo "Showing all LCID traffic"
        echo "----------------------------------------"
        tail -f "$LOG_FILE" | grep --line-buffered "LCID"
    fi
else
    if [ -n "$UE_FILTER" ]; then
        echo "Showing LCID 4 traffic for UE $UE_FILTER"
        echo "----------------------------------------"
        tail -f "$LOG_FILE" | grep --line-buffered "UE $UE_FILTER.*LCID 4"
    else
        echo "Showing LCID 4 traffic only"
        echo "----------------------------------------"
        tail -f "$LOG_FILE" | grep --line-buffered "LCID 4"
    fi
fi

