# job-agent: isolated, always-on Chrome + AI agents (OpenClaw + browser-use)

## Architecture
```
                 your machine (only 127.0.0.1 ports are published)
 ┌────────────────────────── Docker network ─────────────────────────────┐
 │  browser container  (restart: unless-stopped, supervisord)            │
 │   Xvfb :99 → openbox → Chromium (CDP 127.0.0.1:9222, persistent       │
 │   profile volume) → x11vnc → noVNC :6080  (you watch / take over)     │
 │        ▲ shared network namespace (CDP never leaves the container)    │
 │  openclaw container → gateway :18789, controls Chromium via CDP       │
 │  worker container   → browser-use bot (Indeed search/apply, any URL,  │
 │                       scheduler, SQLite application log)              │
 └───────────────────────────────────────────────────────────────────────┘
 Volumes: chrome-profile (logins), openclaw-state, worker-data (db), ./data/resume (read-only), ./data/downloads
```

## Quick start
```bash
cd job-agent
scripts/setup.sh                 # creates .env, builds images
nano .env                        # add ANTHROPIC_API_KEY (or OPENAI), Indeed login
nano worker/profile.yaml         # your details, roles, skills, standard answers
cp ~/resume.pdf data/resume/resume.pdf
scripts/up.sh                    # start everything
scripts/test.sh                  # smoke test
```
Watch the browser: http://localhost:6080/vnc.html (VNC_PASSWORD from .env). First time, log in to Indeed/Google
manually there once, the session is stored in the `chrome-profile` volume.

## Giving tasks
```bash
scripts/task.sh search                                   # apply on Indeed for roles in profile.yaml
scripts/task.sh apply "https://company.com/careers/123"  # any external application form
scripts/task.sh run "open LinkedIn jobs, find remote AI roles, list top 10"
scripts/task.sh claw "Open Indeed and find Python roles in Mumbai"   # via OpenClaw
scripts/task.sh history                                  # what was applied/skipped
```
OpenClaw browser tools (snapshot, click, fill, upload, scroll) also work from its control UI at
http://localhost:18789/ (token in .env) and from chat channels you connect to it.

## Safety defaults (keep them)
* `APPLY_MODE=review`: the agent fills everything but stops before the final Submit. Switch to `auto` only after
  you've reviewed a few runs. `MAX_APPLICATIONS_PER_RUN` caps volume.
* CAPTCHA / OTP / unknown required answer → agent stops with `NEEDS_HUMAN`; you finish it in noVNC.
* Passwords go to the bot as placeholders (browser-use `sensitive_data`), not into the prompt.
* Container is cap-dropped, no-new-privileges, ports bound to 127.0.0.1, CDP never published.
  Chromium runs with `--no-sandbox` (needed for non-root containers), so containment relies on Docker.
* Use a dedicated Indeed/Google account if possible. Indeed's terms restrict automated access, so accounts can be
  rate-limited or banned; keep volumes low and runs spaced out.
* Never mount your home dir or Docker socket into these containers.

## Scale-up roadmap
1. **Now**: single browser, on-demand + scheduled (`SCHEDULE_HOURS`) search.
2. **Multi-profile**: duplicate the `browser` service (different CDP/noVNC ports, own profile volume) per site
   (Indeed, LinkedIn, Naukri, company ATS) to avoid session mixing.
3. **Queue**: add Redis + `rq`; `worker` pulls jobs (apply-url, search, follow-up) so many tasks run in parallel.
4. **More agents** (separate containers, same pattern):
   * resume tailor (rewrites resume/cover letter per job description, outputs PDF to `/resume`)
   * job scorer (ranks postings vs your skills before applying)
   * email/OTP reader (IMAP) so verification codes need no human
   * tracker (SQLite → Notion/Google Sheet) and Telegram/WhatsApp notifications via OpenClaw channels
5. **Observability**: screenshot per step to `/downloads`, Langfuse/Grafana, daily summary message.
6. **Deploy**: same compose file on a cheap VPS, put noVNC behind Tailscale/Cloudflare Access (never open it publicly).

## Troubleshooting
* `docker compose logs -f browser|openclaw|worker`
* Chromium crash-loops: raise `shm_size`, delete `chrome-profile` volume.
* OpenClaw can't see browser: `docker compose exec openclaw openclaw browser status` / `openclaw doctor`.
* Switching LLM provider: edit `.env`, remove the `openclaw-state` volume, then `docker compose up -d`.
# autoAgentsWithVNC
# autoAgentsWithVNC
