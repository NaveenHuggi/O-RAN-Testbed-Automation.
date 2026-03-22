#!/bin/bash
# Start Simple HTTP Server for JFI Dashboard

cd "$(dirname "$0")"

PORT=8080

echo "========================================"
echo "  JFI Dashboard Server"
echo "========================================"
echo ""

# Check if port is in use
if lsof -Pi :$PORT -sTCP:LISTEN -t >& /dev/null ; then
    echo "⚠ Port $PORT already in use"
    echo "Kill existing server? (y/n)"
    read -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        lsof -ti:$PORT | xargs kill -9
        sleep 1
    else
        exit 0
    fi
fi

echo "Starting HTTP server on port $PORT..."
echo ""
echo "✓ Dashboard URL:"
echo "  http://localhost:$PORT/jfi_dashboard.html"
echo ""
echo "Press Ctrl+C to stop"
echo "========================================"
echo ""

python3 -m http.server $PORT
