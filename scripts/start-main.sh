#!/bin/bash
# Start Main Server Services
# Ensure docker-compose is installed and available
if ! command -v docker &> /dev/null; then
    echo "Docker could not be found. Please install Docker first."
    exit 1
fi

echo "Detailed logs will be available via 'docker compose logs -f'"
docker compose -f ../docker-compose.main.yml up -d
echo "Main Server services started."
