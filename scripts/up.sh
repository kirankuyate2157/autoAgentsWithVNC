#!/usr/bin/env bash
set -euo pipefail; cd "$(dirname "$0")/.."
docker compose up -d --build
echo "Waiting for Chromium..."
for i in $(seq 1 30); do
  [ "$(docker inspect -f '{{.State.Health.Status}}' job-agent-browser-1 2>/dev/null)" = healthy ] && break; sleep 3
done
source .env
echo "Watch/control browser : http://localhost:6080/vnc.html  (password: $VNC_PASSWORD)"
echo "OpenClaw control UI   : http://localhost:18789/        (token in .env)"
echo "Run job search        : scripts/task.sh search"
