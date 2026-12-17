# ExInfo.

**Your attention. Your rules.** A text-only, pure-black feed that pulls real posts from Reddit,
YouTube and any website, ranks them with one global preference engine, and sinks what you don't want —
on every platform at once.

> **v0.2 — working app with real sources.** 16 tests passing.

## Features
- **Real sources** (Sources tab): Reddit subreddits, YouTube channels, YouTube topic search, any RSS/Atom feed
- **Auto-sync** every 30 min while running + "Sync now"; already-seen posts are never added twice
- **Unified text feed** P1 → P4 across all platforms; Important / Saved / Pushed down tabs; search; platform filter
- **Not interested** × 4 scopes: this type *anywhere*, on this platform, this source, just this post
- **Global learning** — dislike a type once, it sinks everywhere; repeat dislikes hide it; **Undo / Reset** anytime
- **Why this ranking?** on every post
- **Chrome extension** — send selected text / visible page to ExInfo (only when you click)

## Run it

**Needs:** Python 3.11+ ([python.org](https://www.python.org/downloads/) — on Windows tick "Add to PATH").

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux
pip install -r requirements.txt
copy ..\.env.example .env       # Windows  (macOS/Linux: cp ../.env.example .env)
uvicorn app.main:app --reload
```

Open **http://localhost:8000** → **Sources** → try a quick-add (Hacker News, arXiv) — works with no keys.
Then **Remove MOCK posts** once real ones arrive.

> Upgrading from v0.1? Delete `backend/exinfo.db` once (new columns were added).

### Add Reddit (free, ~2 min)
1. Log in to Reddit → https://www.reddit.com/prefs/apps → **create another app**
2. Name `ExInfo`, type **script**, redirect uri `http://localhost:8000` → Create
3. Copy the id (short string under the app name) and the **secret** into `backend/.env`
4. Restart the server → Sources → add `MachineLearning`, `5G`, `developersIndia`…

### Add YouTube
- **Channels: no key.** Channel page → About → Share → **Copy channel ID** (starts with `UC`) → paste.
- **Topic search:** Google Cloud Console → new project → enable **YouTube Data API v3** → Credentials →
  Create API key → put in `YOUTUBE_API_KEY`. (Each search uses 100 of 10,000 free daily units.)

### Load the Chrome extension
`chrome://extensions` → **Developer mode** on → **Load unpacked** → pick `apps/extension`.

### Tests
`cd backend && pytest`

## Layout
```
backend/app/
  main.py               app, dashboard, background sync
  api/routes.py         feed, content, feedback, preferences
  api/sources.py        sources CRUD, sync, clear mock data
  connectors/           reddit.py, feeds.py (YouTube + RSS), registry.py
  intelligence/         classifier.py (category/summary/dedupe), ranker.py (scoring + learning)
  sync.py               pulls every active source into the feed
  static/index.html     the pure-black dashboard
apps/extension/         Chrome MV3 extension
docs/                   roadmap + next Codex prompts
```

## Ground rules
Official APIs and public feeds only. No passwords stored, no logging into your accounts, no scraping
behind logins. Collected text is untrusted data. Black background, white text, no inline media.
