#!/bin/bash
# Test script to verify traffic routing through 5G userplane

UE_NUM=${1:-1}
UE_NAMESPACE="ue$UE_NUM"

echo "=== Testing Traffic Routing for UE $UE_NUM ==="
echo ""

if ! ip netns list | grep -q "$UE_NAMESPACE"; then
    echo "Error: UE namespace $UE_NAMESPACE does not exist"
    exit 1
fi

echo "1. UE Namespace Routes:"
sudo ip netns exec "$UE_NAMESPACE" ip route 2>/dev/null | head -10
echo ""

echo "2. oaitun Interface:"
sudo ip netns exec "$UE_NAMESPACE" ip addr show 2>/dev/null | grep -A 2 oaitun || echo "  No oaitun interface found"
echo ""

echo "3. Data Network IP (dn_internet):"
DN_IP=$(docker inspect dn_internet --format '{{range $net, $conf := .NetworkSettings.Networks}}{{if eq $net "br-n6"}}{{$conf.IPAddress}}{{end}}{{end}}' 2>/dev/null)
if [ -n "$DN_IP" ]; then
    echo "  dn_internet IP: $DN_IP"
    echo ""
    echo "4. Testing route to $DN_IP:"
    sudo ip netns exec "$UE_NAMESPACE" ip route get "$DN_IP" 2>/dev/null || echo "  Cannot determine route"
else
    echo "  dn_internet container not found"
fi
echo ""

echo "5. PDU Session IP:"
PDU_IP=$(grep "Received PDU Session Establishment Accept" "logs/ue${UE_NUM}_stdout.txt" 2>/dev/null | cut -d ':' -f2 | xargs | tr -d '\r\n')
if [ -n "$PDU_IP" ]; then
    echo "  PDU IP: $PDU_IP"
else
    echo "  PDU IP not found in logs"
fi
