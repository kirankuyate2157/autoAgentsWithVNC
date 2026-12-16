#!/usr/bin/env bash
# End-to-end smoke test. Needs: docker, .env with VNC_PASSWORD + OPENCLAW_GATEWAY_TOKEN + one LLM key.
set -uo pipefail; cd "$(dirname "$0")/.."
pass=0; fail=0
ok(){ echo "  PASS  $1"; pass=$((pass+1)); }
ko(){ echo "  FAIL  $1"; fail=$((fail+1)); }
chk(){ local n="$1"; shift; if "$@" >/dev/null 2>&1; then ok "$n"; else ko "$n"; fi; }

docker compose up -d --build || { echo "compose up failed"; exit 1; }
for i in $(seq 1 40); do curl -sf http://127.0.0.1:6080/vnc.html >/dev/null && break; sleep 3; done

chk "noVNC reachable on localhost:6080"      curl -sf http://127.0.0.1:6080/vnc.html
chk "CDP not exposed on host (isolation)"    bash -c '! curl -sf --max-time 2 http://127.0.0.1:9222/json/version'
chk "Chromium CDP healthy inside container"  docker compose exec -T browser curl -sf http://127.0.0.1:9222/json/version
chk "OpenClaw gateway running"               bash -c 'for i in $(seq 1 20); do docker compose exec -T openclaw openclaw browser status >/dev/null 2>&1 && exit 0; sleep 3; done; exit 1'
chk "OpenClaw can open a page"               docker compose exec -T openclaw openclaw browser open https://example.com
chk "worker selftest (CDP + profile + db)"   docker compose exec -T worker python jobbot.py selftest
chk "Chromium auto-restarts if killed"       bash -c 'docker compose exec -T browser pkill -f "chromium --user-data-dir" ; sleep 12; docker compose exec -T browser curl -sf http://127.0.0.1:9222/json/version'
echo; echo "passed=$pass failed=$fail"; [ $fail -eq 0 ]
