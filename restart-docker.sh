#!/bin/sh
# Stop and remove the Car Finder container, then start a fresh one from the car-finder image.
# Pass your Auto.dev key in as the AUTODEV_API_KEY env var to run the container with live data:
#   AUTODEV_API_KEY=<your-key> ./restart-docker.sh
docker stop car-finder 2>/dev/null
docker rm car-finder 2>/dev/null
docker run -d --name car-finder -p 5000:5000 -e AUTODEV_API_KEY="${AUTODEV_API_KEY:-}" car-finder
