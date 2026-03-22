#!/bin/bash
# Quick test to verify core IP detection
cd "$(dirname "$0")/.."

for UE_NUM in 1 2 3 4 5; do
    echo "=== Testing UE $UE_NUM ==="
    if ip netns list | grep -q "ue$UE_NUM"; then
        echo "  Namespace exists"
        DEFAULT_GW=$(sudo ip netns exec ue$UE_NUM ip route 2>/dev/null | grep "^default" | awk '{print $3}')
        VETH_IP=$(ip addr show v-eth$UE_NUM 2>/dev/null | grep "inet " | awk '{print $2}' | cut -d'/' -f1)
        echo "  Default gateway: $DEFAULT_GW"
        echo "  Veth host IP: $VETH_IP"
        if [ -n "$DEFAULT_GW" ] || [ -n "$VETH_IP" ]; then
            echo "  ✓ Core IP can be determined"
        else
            echo "  ✗ Cannot determine core IP"
        fi
    else
        echo "  Namespace does not exist"
    fi
    echo ""
done
