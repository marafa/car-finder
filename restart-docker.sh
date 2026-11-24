#!/bin/sh
# Stop and remove the Car Finder container, then build and start a fresh one from the car-finder image.
DIR="$(cd "$(dirname "$0")" && pwd)"
AUTODEV_API_KEY=sk_ad_TYs1cLMGDd8QGg2cnH055QaK
cd "$DIR"
docker stop car-finder 2>/dev/null
docker rm car-finder 2>/dev/null
docker build -t car-finder .
docker run -d --name car-finder -p 5000:5000 -e AUTODEV_API_KEY="${AUTODEV_API_KEY:-}" car-finder
# Car Finder is now running; open it at http://127.0.0.1:5000 (or http://<lan-ip>:5000 from other devices on your LAN, e.g. http://192.168.1.223:5000)
#
echo
echo "http://localhost:5000"
