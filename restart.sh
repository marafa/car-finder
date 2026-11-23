#!/usr/bin/env bash

# Kill any running Car Finder server and start a fresh one.
DIR="$(cd "$(dirname "$0")" && pwd)"
pkill -f "python app.py" 2>/dev/null
sleep 1
cd "$DIR"
exec "$DIR/.venv/bin/python" app.py
