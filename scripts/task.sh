#!/usr/bin/env bash
# Usage: scripts/task.sh search | apply <url> | run "any task" | history | selftest
#        scripts/task.sh claw "natural language task for OpenClaw"
set -euo pipefail; cd "$(dirname "$0")/.."
case "${1:-}" in
  claw) shift; docker compose exec openclaw openclaw agent --message "$*" --local ;;
  *)    docker compose exec worker python jobbot.py "$@" ;;
esac
