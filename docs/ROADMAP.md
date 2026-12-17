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

## Next — in this order

| # | Milestone | Key work |
|---|-----------|----------|
| 1 | **Alembic migrations** | Replace `create_all` with versioned migrations |
| 2 | **Your own Reddit/YouTube** | User OAuth: your saved/upvoted posts, liked videos, subscriptions |
| 4 | **LLM intelligence** | Swap `classify()`/`summarize()` for structured LLM output; embeddings in pgvector for semantic search |
| 5 | **Memory sections** | Friends / Celebrities / Gaming / custom folders; P0–P3 manual priority |
| 6 | **Ask ExInfo** | RAG over stored items, answers with source links |
| 7 | **X connector + publishing** | Read via API; compose → preview → approve → POST /2/tweets; `exact_copy` mode never calls the LLM |
| 8 | **Scheduler + daily digest** | Celery Beat + Redis, idempotent jobs |
| 9 | Instagram / Facebook / LinkedIn | Only what each official API permits; show "unsupported" honestly |
| 10 | Deploy | Render (backend) + managed Postgres; HTTPS; encrypted OAuth tokens |

## Scope rules
- People search covers public posts and content you're already allowed to see — no private profiles, DMs, or compiling dossiers on individuals.
- WhatsApp: personal chats only via your own exported chat files.
- Liking a post doesn't mean the API will return it later — collect at the time, via API or the extension.
