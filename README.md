# ExInfo.

**Your attention. Your rules.** A text-only, black-and-white intelligence feed that pulls information
from your platforms, ranks it with one global preference engine, and pushes the stuff you don't want
to the bottom — everywhere at once.

> Status: **v0.1 — foundation.** Backend, ranking + preference learning, dashboard and Chrome extension
> work end to end. Feed starts with clearly-labelled MOCK posts until real connectors land (Reddit and YouTube next).

## What works now

- **Unified text feed** sorted P1 → P4, across all platforms
- **"Not interested"** with 4 scopes: *this type anywhere* (global), *this type on this platform*, *this source*, *just this post*
- **Global learning** — dislike motivational quotes on Instagram and they sink on X, Facebook, Reddit too
- Gentle on one dislike, stronger on repeats; explicit "anywhere" applies immediately
- **Contextual exception** — a relevant post with a fluffy caption isn't buried
- **Why this ranking?** on every item, **Undo / Reset** for every learned rule
- Save, search, platform filter, duplicate detection
- **Chrome extension** — send selected text or the visible page to ExInfo (only when you click)

## Run it (2 minutes)

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open http://localhost:8000 — the dashboard. API docs: http://localhost:8000/docs

Run tests: `cd backend && pytest`

### Load the extension
1. Chrome → `chrome://extensions` → turn on **Developer mode**
2. **Load unpacked** → choose `apps/extension`
3. Select text on any page → ExInfo icon → **Send selected text**

### Optional: Postgres + Redis
```bash
docker compose up -d
# then in backend/.env:
DATABASE_URL=postgresql+psycopg://exinfo:exinfo@localhost:5432/exinfo
```

## Layout

```
backend/app/
  main.py                 FastAPI app + dashboard route
  api/routes.py           /api/feed, /api/content, feedback, preferences
  intelligence/
    classifier.py         category, summary, dedupe hash (keyword MVP → LLM later)
    ranker.py             R = .30T + .25U + .20Q + .15N + .10F ; R_final = max(0, R − P)
  models.py               ContentItem, PreferenceRule, Feedback
  static/index.html       pure-black text dashboard
apps/extension/           Chrome MV3 extension (user-triggered only)
docs/                     architecture, roadmap, Codex prompts
```

## Ground rules

- Official APIs + OAuth only. No password storage, no scraping logins, no CAPTCHA bypass.
- Extension reads a page only when you click.
- Collected text is untrusted data — never treated as instructions.
- Nothing is published without explicit approval (publishing phase).
- Black background, white text, no inline media. Always.
