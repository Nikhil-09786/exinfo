"""Reddit via the official API (application-only OAuth, read-only).

Setup: https://www.reddit.com/prefs/apps -> "create app" -> type "script".
Put the id (under the app name) and secret in backend/.env.
"""
import re
import time
from datetime import datetime, timezone

import httpx

from app.connectors.base import ConnectorError, check
from app.core.config import settings
from app.models import Source
from app.schemas import ContentIn

TOKEN_URL = "https://www.reddit.com/api/v1/access_token"
API = "https://oauth.reddit.com"
_token: dict = {"value": None, "expires": 0.0}


class RedditConnector:
    platform = "reddit"
    kinds = {"subreddit"}

    def missing_config(self, kind: str) -> str | None:
        if not (settings.reddit_client_id and settings.reddit_client_secret):
            return "REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET in backend/.env"
        return None

    def _get_token(self, client: httpx.Client) -> str:
        if _token["value"] and time.time() < _token["expires"] - 60:
            return _token["value"]
        r = client.post(TOKEN_URL, data={"grant_type": "client_credentials"},
                        auth=(settings.reddit_client_id, settings.reddit_client_secret),
                        headers={"User-Agent": settings.reddit_user_agent})
        check(r, "Reddit login")
        body = r.json()
        if "access_token" not in body:
            raise ConnectorError("Reddit login: no token returned — check client id/secret")
        _token["value"] = body["access_token"]
        _token["expires"] = time.time() + float(body.get("expires_in", 3600))
        return _token["value"]

    def fetch(self, source: Source, client: httpx.Client) -> list[ContentIn]:
        name = re.sub(r"^(https?://(www\.)?reddit\.com)?/?r/", "", source.value.strip()).strip("/")
        if not re.fullmatch(r"[A-Za-z0-9_]{2,21}", name):
            raise ConnectorError(f"'{source.value}' isn't a valid subreddit name")
        token = self._get_token(client)
        r = client.get(f"{API}/r/{name}/hot", params={"limit": 25, "raw_json": 1},
                       headers={"Authorization": f"bearer {token}", "User-Agent": settings.reddit_user_agent})
        check(r, f"r/{name}")
        out = []
        for child in r.json().get("data", {}).get("children", []):
            d = child.get("data", {})
            if d.get("stickied") or d.get("over_18"):
                continue
            text = (d.get("selftext") or "").strip() or d.get("title", "")
            out.append(ContentIn(
                platform="reddit", external_id=f"t3_{d['id']}",
                source_url=f"https://www.reddit.com{d.get('permalink', '')}",
                author=f"u/{d.get('author')}" if d.get("author") else None,
                title=f"r/{name}: {d.get('title', '')}"[:500], text=text[:50_000],
                published_at=datetime.fromtimestamp(d.get("created_utc", time.time()), tz=timezone.utc),
            ))
        return out
