# ExInfo roadmap

## ✅ v0.1 — Foundation (done)
- FastAPI backend, SQLite/Postgres, unified content schema
- Universal ranking + global preference learning (4 scopes, undo, reset, "why this ranking")
- Pure-black text dashboard: feed, Important, Saved, Pushed down, search, platform filter
- Chrome MV3 extension: send selection / visible page on click
- 9 passing tests

## ✅ v0.2 — Real sources (done)
- Sources page: Reddit (official API), YouTube channels (no key) + topic search, any RSS feed
- Auto-sync every 30 min, Sync now, dedupe by post id, clear mock data
- 16 passing tests

## ✅ v0.3 — WhatsApp/Instagram capture (done)
- Extension auto-goes through WhatsApp statuses, Instagram stories and feed at a human pace, with a limit

## ✅ v0.4 — Memory, digest, Ask (done)
- Memory sections with auto-filing by topic and by person; unread counts; manual P0–P3
- Daily digest (24 h / 3 d / 7 d); Ask ExInfo with optional AI answers citing sources
- Database auto-upgrade (no more deleting exinfo.db), one-click start scripts, GitHub Actions tests

## ✅ v0.5 — Private, smarter, in your control (done)
- Backend locked to the dashboard + extension (Origin and Host checks, no wildcard CORS)
- Optional AI labelling: summaries, categories, deadlines/actions, batched with keyword fallback
- Export / delete everything, automatic cleanup of old unkept posts
- Daily digest notification from the extension

## Next — in this order

| # | Milestone | Key work |
|---|-----------|----------|
| 1 | **Semantic search** | Embeddings so Ask finds posts by meaning, not just words |
| 2 | **Your own Reddit/YouTube** | User OAuth: your saved/upvoted posts, liked videos, subscriptions |
| 3 | **X connector + publishing** | Read via API; compose → preview → approve → POST /2/tweets; `exact_copy` never calls the AI |
| 5 | Instagram / Facebook / LinkedIn APIs | Only what each official API permits; show "unsupported" honestly |
| 6 | Deploy | Hosted backend + Postgres; HTTPS; login; encrypted OAuth tokens |

## Scope rules
- People search covers public posts and content you're already allowed to see — no private profiles, DMs, or compiling dossiers on individuals.
- WhatsApp: personal chats only via your own exported chat files.
- Liking a post doesn't mean the API will return it later — collect at the time, via API or the extension.
