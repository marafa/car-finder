#!/usr/bin/env bash
# Car Finder Docker management script.
# Usage: ./docker.sh [start|stop|restart]
#   start   - Start the container if it exists (but not running)
#   stop    - Stop the running container
#   restart - Stop, remove, rebuild, and start fresh (default)

DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR"

ACTION="${1:-restart}"

case "$ACTION" in
  start)
    echo "Starting Car Finder ..."
    docker start car-finder 2>/dev/null || docker run -d --name car-finder -p 6500:6500 -e AUTODEV_API_KEY="${AUTODEV_API_KEY:-}" car-finder
    ;;
  stop)
    echo "Stopping Car Finder ..."
    docker stop car-finder 2>/dev/null
    exit 0
    ;;
  restart)
    echo "Restarting Car Finder ..."
    docker stop car-finder 2>/dev/null
    docker rm car-finder 2>/dev/null
    docker build -t car-finder .
    echo "Running ..."
    # Pass AUTODEV_API_KEY from host environment or .env file
    # App runs on port 6500; map host port 6500 to container port 6500
    docker run -d --name car-finder -p 6500:6500 -e AUTODEV_API_KEY="${AUTODEV_API_KEY:-}" car-finder
    ;;
esac