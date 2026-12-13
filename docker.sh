#!/usr/bin/env bash
# Stop and remove the Car Finder container, then build and start a fresh one from the car-finder image.
# The AUTODEV_API_KEY can be set via the .env file or environment variable.

DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR"

echo "Stopping ..."
docker stop car-finder 2>/dev/null

echo "Removing ..."
docker rm car-finder 2>/dev/null

echo "Building ..."
docker build -t car-finder .

echo "Running ..."
# Pass AUTODEV_API_KEY from host environment or .env file
# App runs on port 6500; map host port 6500 to container port 6500
docker run -d --name car-finder -p 6500:6500 -e AUTODEV_API_KEY="${AUTODEV_API_KEY:-}" car-finder

echo
echo "Car Finder container status:"
docker ps --filter name=car-finder --format "table {{.Names}}\t{{.Status}}"

echo
echo "Car Finder is now running."
echo
echo "Open it at:"
echo "  - Localhost:  http://localhost:6500"
echo "  - Hostname:   http://$(hostname -s).local:6500"
LAN_IP="$(hostname -I 2>/dev/null | awk '{print $1}')"
echo "  - LAN IP:     http://$LAN_IP:6500"

echo
echo "From other devices on your LAN, use the LAN IP, e.g.:"
echo "  http://$LAN_IP:6500"