#!/usr/bin/env bash
# Car Finder Docker management script.
# Usage: ./docker.sh [start|stop|restart]
#   start   - Start the container (maps port 6500, shows access URLs)
#   stop    - Stop the running container
#   restart - Stop, remove, rebuild, and start fresh (default)

# Display help/usage screen
if [ "$1" = "-h" ] || [ "$1" = "--help" ]; then
    echo "Car Finder Docker Management Script"
    echo ""
    echo "Usage: ./docker.sh [command]"
    echo ""
    echo "Commands:"
    echo "  start       Start the container and show access URLs"
    echo "  stop        Stop the running container"
    echo "  restart     Stop, remove, rebuild, and start fresh (default)"
    echo "  -h, --help  Show this help screen"
    echo ""
    echo "Examples:"
    echo "  ./docker.sh start       Start the app on port 6500"
    echo "  ./docker.sh stop        Stop the running container"
    echo "  ./docker.sh restart     Full restart with image rebuild"
    exit 0
fi

DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR"

ACTION="${1:-restart}"

case "$ACTION" in
  start)
    echo "Starting Car Finder ..."
    docker start car-finder 2>/dev/null || docker run -d --name car-finder -p 6500:6500 -e AUTODEV_API_KEY="${AUTODEV_API_KEY:-}" car-finder
    # Show container status and access info after starting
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
    # Show container status and access info after restart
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
    ;;
esac