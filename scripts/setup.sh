#!/usr/bin/env bash
# One-time setup: checks Docker, creates .env with random secrets, builds images.
set -euo pipefail
cd "$(dirname "$0")/.."
command -v docker >/dev/null || { echo "Install Docker first: https://docs.docker.com/get-docker/"; exit 1; }
docker compose version >/dev/null || { echo "Need Docker Compose v2"; exit 1; }
if [ ! -f .env ]; then
  cp .env.example .env
  sed -i.bak "s/^VNC_PASSWORD=.*/VNC_PASSWORD=$(openssl rand -hex 6)/" .env
  sed -i.bak "s/^OPENCLAW_GATEWAY_TOKEN=.*/OPENCLAW_GATEWAY_TOKEN=$(openssl rand -hex 24)/" .env
  rm -f .env.bak
  echo ">> .env created. EDIT IT NOW: add ANTHROPIC_API_KEY (or OPENAI_API_KEY) and Indeed login."
fi
[ -f data/resume/resume.pdf ] || echo ">> Put your resume at data/resume/resume.pdf"
echo ">> Edit worker/profile.yaml with your details."
docker compose build
echo "Setup done. Next: scripts/up.sh"
