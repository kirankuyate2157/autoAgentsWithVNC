#!/bin/sh
set -e
CFG="$HOME/.openclaw/openclaw.json"

if [ ! -f "$CFG" ]; then
  PROVIDER="${LLM_PROVIDER:-anthropic}"
  # Fall back when the preferred provider has no key configured.
  if [ "$PROVIDER" = "anthropic" ] && [ -z "${ANTHROPIC_API_KEY:-}" ]; then
    if [ -n "${OPENAI_API_KEY:-}" ]; then
      echo "ANTHROPIC_API_KEY not set -> falling back to OpenAI"
      PROVIDER=openai
    elif [ -n "${GOOGLE_API_KEY:-}" ]; then
      echo "ANTHROPIC_API_KEY not set -> falling back to Google Gemini"
      PROVIDER=google
    fi
  fi
  case "$PROVIDER" in
    openai)    AUTH="--auth-choice openai-api-key --openai-api-key ${OPENAI_API_KEY:?OPENAI_API_KEY missing}" ;;
    google)    AUTH="--auth-choice gemini-api-key --gemini-api-key ${GOOGLE_API_KEY:?GOOGLE_API_KEY missing}" ;;
    *)         AUTH="--auth-choice apiKey --anthropic-api-key ${ANTHROPIC_API_KEY:?ANTHROPIC_API_KEY missing}" ;;
  esac
  # shellcheck disable=SC2086
  openclaw onboard --non-interactive --accept-risk $AUTH \
    --gateway-auth token --gateway-token "${OPENCLAW_GATEWAY_TOKEN:?token missing}" \
    --gateway-bind lan --gateway-port 18789 \
    --skip-health --skip-daemon --skip-channels --skip-skills --skip-ui
fi

# Attach to the Chromium that lives in the "browser" container (same network namespace).
openclaw config set browser.enabled true
openclaw config set browser.cdpUrl http://127.0.0.1:9222
openclaw config set browser.attachOnly true

exec openclaw gateway --port 18789
