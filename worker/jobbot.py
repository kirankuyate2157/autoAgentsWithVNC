"""jobbot - drives the shared Chromium (CDP) with a browser-use agent.

Commands
  python jobbot.py selftest                 # no LLM: proves Chromium is reachable
  python jobbot.py search                   # search Indeed for roles in profile.yaml and apply
  python jobbot.py apply <url>              # open one job / external form and fill it
  python jobbot.py run "<free-form task>"   # any browser task
  python jobbot.py daemon                   # idle, or run `search` every SCHEDULE_HOURS
  python jobbot.py history                  # show logged applications
Safety
  APPLY_MODE=review (default): fill everything, STOP before the final Submit.
  APPLY_MODE=auto            : submit. Capped by MAX_APPLICATIONS_PER_RUN.
  CAPTCHA / OTP / unknown required answer -> agent stops with NEEDS_HUMAN; you finish via noVNC.
"""
import asyncio, json, os, sqlite3, sys, time, urllib.request
from pathlib import Path

import yaml

CDP = "http://127.0.0.1:9222"
DB = Path(os.getenv("DB_PATH", "/data/jobbot.db"))
PROFILE = Path(os.getenv("PROFILE_PATH", "/app/profile.yaml"))
MODE = os.getenv("APPLY_MODE", "review").lower()
MAX_APPS = int(os.getenv("MAX_APPLICATIONS_PER_RUN", "5"))


# ---------- storage ----------
def db():
    DB.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB)
    c.execute("""CREATE TABLE IF NOT EXISTS applications(
        id INTEGER PRIMARY KEY, ts TEXT, title TEXT, company TEXT, url TEXT UNIQUE,
        status TEXT, note TEXT)""")
    return c


def already_seen(limit=200):
    with db() as c:
        return [f"{t} @ {co}" for t, co in c.execute(
            "SELECT title, company FROM applications ORDER BY id DESC LIMIT ?", (limit,))]


def log_results(items):
    with db() as c:
        for it in items:
            c.execute("INSERT OR IGNORE INTO applications(ts,title,company,url,status,note) VALUES(?,?,?,?,?,?)",
                      (time.strftime("%F %T"), it.get("title", ""), it.get("company", ""),
                       it.get("url", ""), it.get("status", ""), it.get("note", "")))


# ---------- helpers ----------
def cdp_ready():
    try:
        with urllib.request.urlopen(f"{CDP}/json/version", timeout=3) as r:
            return json.load(r)
    except Exception:
        return None


def load_profile():
    return yaml.safe_load(PROFILE.read_text())


DEFAULT_MODELS = {
    "anthropic": "claude-sonnet-5-5",
    "openai": "gpt-4.1",
    "google": "gemini-3.8-flash",
    "groq": "openai/gpt-oss-120b",
    "openrouter": "openrouter/free",
}
_LLM_OK = {}  # provider -> key check result, so the probe runs once per process


def _provider_key(provider):
    return {
        "anthropic": os.getenv("ANTHROPIC_API_KEY"),
        "openai": os.getenv("OPENAI_API_KEY"),
        "google": os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY"),
        "groq": os.getenv("GROQ_API_KEY"),
        "openrouter": os.getenv("OPENROUTER_API_KEY"),
    }.get(provider)


def _probe(provider, key):
    """Cheap request that only checks whether the key is accepted (no tokens spent)."""
    base = os.getenv("OPENAI_BASE_URL", "").rstrip("/") if provider == "openai" else ""
    url, headers = {
        "anthropic": ("https://api.anthropic.com/v1/models",
                      {"x-api-key": key, "anthropic-version": "2023-06-01"}),
        "google": ("https://generativelanguage.googleapis.com/v1beta/models",
                   {"x-goog-api-key": key}),
        "groq": ("https://api.groq.com/openai/v1/models",
                 {"Authorization": f"Bearer {key}"}),
        "openrouter": ("https://openrouter.ai/api/v1/key",
                       {"Authorization": f"Bearer {key}"}),
        "openai": (f"{base or 'https://api.openai.com/v1'}/models",
                   {"Authorization": f"Bearer {key}"}),
    }[provider]
    # Some providers (Groq/Cloudflare) reject the default Python-urllib agent.
    headers = {"User-Agent": "job-agent/1.0", **headers}
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=8) as r:
            return r.status == 200
    except Exception:
        return False


def _provider_works(provider, key):
    if provider not in _LLM_OK:
        _LLM_OK[provider] = _probe(provider, key)
    return _LLM_OK[provider]


def _model_fits(provider, model):
    if provider == "anthropic":
        return model.startswith("claude")
    if provider == "google":
        return model.startswith("gemini")
    return not model.startswith(("claude", "gemini"))


def _model_for(provider):
    """Per-provider override, else LLM_MODEL when it matches, else a free default."""
    specific = os.getenv(f"{provider.upper()}_MODEL")
    if specific:
        return specific
    generic = os.getenv("LLM_MODEL", "").strip()
    if generic and _model_fits(provider, generic):
        return generic
    return DEFAULT_MODELS.get(provider, "gpt-4.1")


def _build_llm(provider, key):
    from browser_use.llm import ChatAnthropic, ChatGoogle, ChatOpenAI
    model = _model_for(provider)
    if provider == "anthropic":
        return ChatAnthropic(model=model, api_key=key)
    if provider == "google":
        return ChatGoogle(model=model, api_key=key)
    base_url = {
        "groq": "https://api.groq.com/openai/v1",
        "openrouter": "https://openrouter.ai/api/v1",
        "openai": os.getenv("OPENAI_BASE_URL") or None,
    }[provider]
    return ChatOpenAI(model=model, api_key=key, base_url=base_url)


def make_llm():
    """Try LLM_PROVIDER first, then LLM_FALLBACKS (default: groq,openrouter)."""
    preferred = os.getenv("LLM_PROVIDER", "anthropic").strip().lower()
    fallbacks = [p.strip().lower() for p in
                 os.getenv("LLM_FALLBACKS", "groq,openrouter").split(",") if p.strip()]
    chain = [preferred] + [p for p in fallbacks if p != preferred]
    for provider in chain:
        key = _provider_key(provider)
        if not key:
            continue
        if _provider_works(provider, key):
            print(f"Using LLM provider: {provider} ({_model_for(provider)})", file=sys.stderr)
            return _build_llm(provider, key)
        print(f"LLM provider {provider} failed its key check, trying next", file=sys.stderr)
    sys.exit("No working LLM key. Set GOOGLE_API_KEY, GROQ_API_KEY, OPENROUTER_API_KEY, "
             "OPENAI_API_KEY or ANTHROPIC_API_KEY")


RULES = f"""
GENERAL RULES
- You control a real Chrome inside a sandbox. Scroll, read the whole page, then act.
- Use ONLY facts from the applicant profile. Never invent employers, degrees, numbers or answers.
  If a REQUIRED field has no answer in the profile, stop and reply NEEDS_HUMAN: <what is missing>.
- If you hit a CAPTCHA, OTP/2FA code, ID check or payment request: stop and reply NEEDS_HUMAN: <what>.
- Upload the resume from the path in the profile when a resume/CV upload is requested.
- Credentials are provided as placeholders (e.g. <secret>indeed_password</secret>); type them exactly as given.
- Application mode = {MODE.upper()}.
  REVIEW: complete every step and field but DO NOT click the final Submit/Apply button; report 'ready_for_review'.
  AUTO: submit, then confirm the success page and report 'submitted'.
- Never apply twice to the same job. Never click ads, paid upgrades or unrelated links.
"""


async def run_agent(task: str, max_steps=80):
    from browser_use import Agent, Browser
    if not cdp_ready():
        sys.exit(f"Chromium not reachable at {CDP}. Is the browser container up?")
    browser = Browser(cdp_url=CDP, keep_alive=True)
    secrets = {k: v for k, v in {
        "indeed_email": os.getenv("INDEED_EMAIL"), "indeed_password": os.getenv("INDEED_PASSWORD")}.items() if v}
    agent = Agent(task=task, llm=make_llm(), browser=browser,
                  sensitive_data=secrets or None, extend_system_message=RULES)
    history = await agent.run(max_steps=max_steps)
    return history.final_result() or ""


def profile_block():
    return "APPLICANT PROFILE (yaml):\n" + PROFILE.read_text()


# ---------- commands ----------
async def cmd_search():
    p = load_profile()
    seen = already_seen()
    task = f"""{profile_block()}

GOAL: Apply on Indeed (https://in.indeed.com) to up to {MAX_APPS} jobs that match the roles/skills/locations above.
1. Open Indeed. If logged out, log in with <secret>indeed_email</secret> / <secret>indeed_password</secret>
   (or finish via NEEDS_HUMAN if a code is required).
2. Search each role in profile.search.roles for profile.search.locations. Prefer 'Easily apply' jobs.
3. Read each job fully. Apply only if it fits the skills and avoids exclude_keywords.
4. Fill all steps: contact info, resume upload, screening questions (from profile.answers), review page.
5. Skip anything already handled: {json.dumps(seen[:100])}
FINISH with a JSON list: [{{"title":..,"company":..,"url":..,"status":"submitted|ready_for_review|skipped|needs_human","note":..}}]
"""
    out = await run_agent(task, max_steps=150)
    print(out)
    try:
        start, end = out.index("["), out.rindex("]") + 1
        log_results(json.loads(out[start:end]))
    except Exception:
        print("(could not parse result list; nothing logged)")


async def cmd_apply(url):
    task = f"""{profile_block()}

GOAL: Open {url} and complete the application (external company site, ATS, or Google/Typeform form).
Create an account / log in only if required, using the profile email. Handle multi-step forms, dropdowns,
radio buttons, date pickers, file upload, and consent checkboxes. Scroll to find hidden fields and errors.
FINISH with JSON: [{{"title":..,"company":..,"url":"{url}","status":"submitted|ready_for_review|needs_human","note":..}}]"""
    out = await run_agent(task)
    print(out)
    try:
        log_results(json.loads(out[out.index("["): out.rindex("]") + 1]))
    except Exception:
        pass


async def cmd_run(text):
    print(await run_agent(f"{profile_block()}\n\nTASK: {text}"))


def cmd_selftest():
    v = cdp_ready()
    if not v:
        sys.exit("FAIL: Chromium CDP not reachable")
    print("OK  Chromium:", v.get("Browser"))
    req = urllib.request.Request(f"{CDP}/json/new?https://example.com", method="PUT")
    urllib.request.urlopen(req, timeout=10).read()
    time.sleep(3)
    with urllib.request.urlopen(f"{CDP}/json/list", timeout=5) as r:
        tabs = json.load(r)
    assert any("Example Domain" in t.get("title", "") for t in tabs), "example.com did not load"
    print("OK  page load via CDP (Example Domain)")
    p = load_profile()
    print("OK  profile.yaml parsed:", p["name"], "| roles:", ", ".join(p["search"]["roles"]))
    db().close()
    print("OK  sqlite log ready at", DB)
    print("SELFTEST PASSED")


def cmd_history():
    with db() as c:
        for row in c.execute("SELECT ts,status,title,company,url FROM applications ORDER BY id DESC LIMIT 50"):
            print(" | ".join(map(str, row)))


async def cmd_daemon():
    hrs = float(os.getenv("SCHEDULE_HOURS", "0"))
    print(f"jobbot daemon up. mode={MODE} schedule_hours={hrs}")
    while True:
        if hrs > 0:
            try:
                await cmd_search()
            except SystemExit as e:
                print(e)
            except Exception as e:
                print("run failed:", e)
            await asyncio.sleep(hrs * 3600)
        else:
            await asyncio.sleep(3600)


def main():
    a = sys.argv[1:] or ["selftest"]
    c = a[0]
    if c == "selftest": cmd_selftest()
    elif c == "history": cmd_history()
    elif c == "search": asyncio.run(cmd_search())
    elif c == "apply" and len(a) > 1: asyncio.run(cmd_apply(a[1]))
    elif c == "run" and len(a) > 1: asyncio.run(cmd_run(" ".join(a[1:])))
    elif c == "daemon": asyncio.run(cmd_daemon())
    else: sys.exit(__doc__)


if __name__ == "__main__":
    main()
