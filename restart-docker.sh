#!/bin/sh
# Stop and remove the Car Finder container, then start a fresh one from the car-finder image.
docker stop car-finder 2>/dev/null
docker rm car-finder 2>/dev/null
docker run -d --name car-finder -p 5000:5000 car-finder
