# Next prompts for Codex (use one at a time)

Give Codex this repo, then paste a prompt. Always end with: *"Run `pytest` and keep all tests passing."*

## Prompt A — Alembic
Add Alembic to `backend/`. Generate an initial migration from `app/models.py`. Remove
`Base.metadata.create_all` from `main.py` and document `alembic upgrade head` in the README.
Tests may keep using `create_all`.

## Prompt B — Connector interface + Reddit
Create `backend/app/connectors/base.py` with an abstract `Connector`:
`name`, `capabilities() -> set[str]`, `fetch(since) -> list[ContentIn]`, `status()`.
Implement `connectors/reddit.py` using Reddit's official OAuth API (script/installed app).
Fetch posts from subreddits listed in a new `REDDIT_SUBREDDITS` setting and the user's saved posts.
Pass every item through `app.api.routes.ingest()`. Handle 429s with backoff, store a checkpoint,
never store passwords. Add `POST /api/connectors/reddit/sync`. Mock HTTP in tests.
Don't train on Reddit content; store only text + link.

## Prompt C — YouTube
Same interface. YouTube Data API v3: `search.list` for configured topics (watch quota),
`videos.list` for metadata. Summarise from title + description; only use transcripts that
are legitimately available. Add `POST /api/connectors/youtube/sync`.

## Prompt D — LLM classifier/summariser
Behind a flag `LLM_API_KEY`, replace `classify()` and `summarize()` with an LLM call returning
JSON `{category, summary, entities, is_opportunity, deadline}` validated by Pydantic. Fall back to
the keyword version on any error. Wrap collected text in delimiters and instruct the model it is
untrusted data. Keep function signatures unchanged.

## Prompt E — Memory sections
Add `memory_folders` (name, parent_id) and `memory_items` linking content to folders with a manual
priority P0–P3. Dashboard: "Memory" nav tab, folder list, move item to folder. Pure black UI only.
