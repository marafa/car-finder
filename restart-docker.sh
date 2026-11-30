#!/usr/bin/env bash

# Stop and remove the Car Finder container, then build and start a fresh one from the car-finder image.

DIR="$(cd "$(dirname "$0")" && pwd)"
AUTODEV_API_KEY=sk_ad_TYs1cLMGDd8QGg2cnH055QaK
cd "$DIR"
LAN_IP="$(hostname -I 2>/dev/null | awk '{print $1}')"

echo "Stopping ..."
docker stop car-finder 2>/dev/null

echo "Removing ..."
docker rm car-finder 2>/dev/null

echo "Building ..."
docker build -t car-finder .

echo "Running ..."
docker run -d --name car-finder -p 6500:5000 -e AUTODEV_API_KEY="${AUTODEV_API_KEY:-}" car-finder

echo
echo "Car Finder container status:"
docker ps --filter name=car-finder --format "table {{.Names}}\t{{.Status}}"

echo
echo "Car Finder is now running."
echo
echo "Open it at:"
echo "  - Localhost:  http://localhost:6500"
echo "  - Hostname:   http://$(hostname -s).local:6500"
echo "  - LAN IP:     http://$LAN_IP:6500"

echo
echo "From other devices on your LAN, use the LAN IP, e.g.:"
echo "  http://$LAN_IP:6500"
