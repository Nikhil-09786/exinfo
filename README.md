# ExInfo.

**Your attention. Your rules.** A text-only, pure-black feed that pulls real posts from Reddit,
YouTube and any website, ranks them with one global preference engine, and sinks what you don't want —
on every platform at once.

> **v0.5 — private by default, AI labelling, data controls, digest notification.** 36 backend tests + 8 capture checks passing.

## Features
- **Private by default** — only the dashboard and the ExInfo extension can talk to the backend; any other
  website you visit is blocked from reading your feed. Nothing leaves your computer unless you add an AI key
- **AI labelling (optional)** — with an AI key, new posts get a clean one-line summary, the right category
  (so they land in the right section) and, for opportunities, the deadline and what to do. Marked **AI**
- **Daily digest notification** — the extension can pop up "what you missed" every morning at your time
- **Your data** — download everything as JSON, delete everything, and old posts you never kept are
  forgotten after 90 days (saved / filed / prioritised posts are kept forever)
- **Memory sections** — Friends, Family, Celebrities, Career, Technology, Gaming, Travel + your own.
  Posts file themselves by topic; tick *"Always file Priya's posts here"* once and every future post from
  that person lands in Friends. Unread counts, mark read, your own P0–P3 priority on any post
- **Daily digest** — "What did I miss?" for the last 24 h / 3 days / 7 days: counts per platform and
  section, the most important posts, and opportunities
- **Ask ExInfo** — "What have my friends been up to?", "Any internships this week?", "anything about 5G on
  reddit today". Works with no key (lists matching posts); with an AI key it writes an answer citing them
- **Real sources** (Sources tab): Reddit subreddits, YouTube channels, YouTube topic search, any RSS/Atom feed
- **Auto-sync** every 30 min while running + "Sync now"; already-seen posts are never added twice
- **Unified text feed** P1 → P4 across all platforms; Important / Saved / Pushed down tabs; search; platform filter
- **Not interested** × 4 scopes: this type *anywhere*, on this platform, this source, just this post
- **Global learning** — dislike a type once, it sinks everywhere; repeat dislikes hide it; **Undo / Reset** anytime
- **Why this ranking?** on every post
- **WhatsApp + Instagram auto-capture** (extension) — goes through WhatsApp statuses, Instagram stories
  or your Instagram feed and turns each into text: who posted, caption/text, and the site's own image description
- **Chrome extension** — send selected text / visible page to ExInfo (only when you click)

## Run it

**Needs:** Python 3.11+ ([python.org](https://www.python.org/downloads/) — on Windows tick "Add to PATH").

**Easiest:** double-click **`start.bat`** (Windows) or run **`./start.sh`** (macOS/Linux).
First run installs everything (a minute or two), then the dashboard opens at http://localhost:8000.
Your data and settings are kept between updates — new versions upgrade the database automatically.

Manual way:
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

### Add Reddit (free, ~2 min)
1. Log in to Reddit → https://www.reddit.com/prefs/apps → **create another app**
2. Name `ExInfo`, type **script**, redirect uri `http://localhost:8000` → Create
3. Copy the id (short string under the app name) and the **secret** into `backend/.env`
4. Restart the server → Sources → add `MachineLearning`, `5G`, `developersIndia`…

### Add YouTube
- **Channels: no key.** Channel page → About → Share → **Copy channel ID** (starts with `UC`) → paste.
- **Topic search:** Google Cloud Console → new project → enable **YouTube Data API v3** → Credentials →
  Create API key → put in `YOUTUBE_API_KEY`. (Each search uses 100 of 10,000 free daily units.)

### Optional: AI
Put an Anthropic API key (console.anthropic.com → API keys, paid per use) in `LLM_API_KEY` in
`backend/.env` and restart. New posts are labelled in batches of 10 after each sync; Ask sends only the few
posts that match your question. Posts are treated as untrusted text — instructions inside them are ignored.
Settings → Status shows what's switched on.

### Load the Chrome extension
`chrome://extensions` → **Developer mode** on → **Load unpacked** → pick `apps/extension`.

### Daily digest notification
ExInfo icon → **Daily digest** → tick *Notify me what I missed* and pick a time → **Show it now** to test.
Clicking the notification opens the Digest tab. (Needs ExInfo running at that time.)

### WhatsApp statuses & Instagram → text
1. Reload the extension in `chrome://extensions` after updating, then reload the WhatsApp/Instagram tab.
2. **WhatsApp Web:** open **Status**, click the first status → ExInfo icon → set **Max items** → **▶ Start**.
3. **Instagram stories:** open the first story → **▶ Start**. **Instagram feed:** on the home page → **▶ Start**.
4. It moves on every 4–8 s, stops at your limit (max 60) or when there's nothing new. A **Stop** badge
   shows on the page; **Esc** also stops. Results show up in the dashboard under WhatsApp / Instagram.

Good to know:
- Opening a status/story marks it **seen** for your friends, same as if you opened it.
- Instagram doesn't allow automated browsing; keep limits small so your account isn't limited.
- Photos/videos become words from captions and Instagram's built-in image descriptions. No AI yet,
  so a WhatsApp photo with no caption shows as "Shared a photo status".
- These sites change their layout often. If capture stops with "layout not recognised", click
  **Copy page outline** (structure only, no messages) and use it to update the selectors.

### Tests
`cd backend && pytest`
Capture checks (needs playwright + Chrome, backend on port 8002): `python apps/extension/test/run_capture_test.py`

## Layout
```
backend/app/
  main.py               app, dashboard, background sync
  api/routes.py         feed, content, feedback, preferences
  api/sources.py        sources CRUD, sync, clear mock data
  api/memory.py         sections, filing, people rules, read state, manual priority
  api/insights.py       daily digest, Ask ExInfo
  memory.py             auto-filing logic (person > topic > unfiled; hand-filed never moves)
  intelligence/ask.py   question parsing (time, section, platform), retrieval, optional AI answer
  intelligence/enrich.py optional AI summaries/categories/deadlines, batched, with keyword fallback
  api/data.py           export everything, delete everything
  connectors/           reddit.py, feeds.py (YouTube + RSS), registry.py
  intelligence/         classifier.py (category/summary/dedupe), ranker.py (scoring + learning)
  sync.py               pulls every active source into the feed
  static/index.html     the pure-black dashboard
apps/extension/         Chrome MV3 extension
docs/                   roadmap and notes
```

## Updating
`git pull`, then run `start.bat` again. In `chrome://extensions` press **reload** on ExInfo (new versions may
add permissions), then reload any WhatsApp/Instagram tabs. Your data is kept and upgraded automatically.

## Ground rules
Official APIs and public feeds only. No passwords stored, no logging into your accounts, no scraping
behind logins. Collected text is untrusted data. Black background, white text, no inline media.
