import json

import httpx
import pytest

from app.core.config import settings

YT_FEED = b"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns:yt="http://www.youtube.com/xml/schemas/2015" xmlns:media="http://search.yahoo.com/mrss/"
      xmlns="http://www.w3.org/2005/Atom">
 <entry>
  <id>yt:video:abc123</id><yt:videoId>abc123</yt:videoId>
  <title>New AI agent benchmark explained</title>
  <link rel="alternate" href="https://www.youtube.com/watch?v=abc123"/>
  <author><name>Example Tech</name></author>
  <published>2026-12-17T10:00:00+00:00</published>
  <media:group><media:description>We test machine learning agents on 50 tasks.</media:description></media:group>
 </entry>
</feed>"""

RSS = b"""<?xml version="1.0"?><rss version="2.0"><channel><title>Blog</title>
<item><title>Internship season opens</title><link>https://blog.example/intern</link>
<guid>post-1</guid><description>&lt;p&gt;Applications for &lt;b&gt;AI internship&lt;/b&gt; roles are open.&lt;/p&gt;</description>
<pubDate>Wed, 16 Dec 2026 09:00:00 GMT</pubDate></item></channel></rss>"""

REDDIT = {"data": {"children": [
    {"data": {"id": "p1", "title": "Best resources for 5G PHY?", "selftext": "Looking for wireless research papers.",
              "author": "someone", "permalink": "/r/5G/comments/p1/x/", "created_utc": 1797500000}},
    {"data": {"id": "p2", "title": "Pinned rules", "selftext": "", "stickied": True, "author": "mod",
              "permalink": "/r/5G/comments/p2/", "created_utc": 1797500000}},
]}}


def handler(req: httpx.Request) -> httpx.Response:
    u = str(req.url)
    if "youtube.com/feeds" in u:
        return httpx.Response(200, content=YT_FEED)
    if "blog.example/feed" in u:
        return httpx.Response(200, content=RSS)
    if "reddit.com/api/v1/access_token" in u:
        return httpx.Response(200, json={"access_token": "tok", "expires_in": 3600})
    if "oauth.reddit.com/r/5G/hot" in u:
        assert req.headers["Authorization"] == "bearer tok"
        return httpx.Response(200, content=json.dumps(REDDIT))
    if "googleapis.com/youtube/v3/search" in u:
        return httpx.Response(200, json={"items": [{"id": {"videoId": "v9"}, "snippet": {
            "title": "Hackathon tips &amp; tricks", "description": "How to win a hackathon",
            "channelTitle": "Dev", "publishedAt": "2026-12-17T08:00:00Z"}}]})
    if "broken.example" in u:
        return httpx.Response(200, content=b"<html>not a feed</html>")
    return httpx.Response(404)


@pytest.fixture()
def fake_net(monkeypatch):
    make = lambda: httpx.Client(transport=httpx.MockTransport(handler))  # noqa: E731
    monkeypatch.setattr("app.sync.make_client", make)
    monkeypatch.setattr("app.api.sources.make_client", make)


def add(client, **body):
    r = client.post("/api/sources", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def items(client):
    return client.get("/api/feed", params={"include_suppressed": True}).json()


def test_youtube_channel_no_key(client, fake_net):
    s = add(client, platform="youtube", kind="channel", value="UC" + "a" * 22)
    assert s["ready"] and s["last_error"] is None and s["last_added"] == 1
    it = items(client)[0]
    assert it["platform"] == "youtube" and it["source_url"].endswith("abc123")
    assert "50 tasks" in it["summary"] and it["author"] == "Example Tech"


def test_rss_strips_html_and_dedupes_on_resync(client, fake_net):
    s = add(client, platform="web", kind="rss", value="https://blog.example/feed")
    assert s["last_added"] == 1
    assert items(client)[0]["summary"] == "Applications for AI internship roles are open."
    again = client.post(f"/api/sources/{s['id']}/sync").json()
    assert again["last_added"] == 0 and len(items(client)) == 1


def test_reddit_needs_keys_then_works(client, fake_net, monkeypatch):
    s = add(client, platform="reddit", kind="subreddit", value="r/5G")
    assert not s["ready"] and "REDDIT_CLIENT_ID" in s["last_error"]

    monkeypatch.setattr(settings, "reddit_client_id", "id")
    monkeypatch.setattr(settings, "reddit_client_secret", "secret")
    s = client.post(f"/api/sources/{s['id']}/sync").json()
    assert s["last_error"] is None and s["last_added"] == 1  # stickied post skipped
    it = items(client)[0]
    assert it["title"].startswith("r/5G:") and it["source_url"].startswith("https://www.reddit.com/r/5G/")


def test_youtube_search_with_key(client, fake_net, monkeypatch):
    monkeypatch.setattr(settings, "youtube_api_key", "k")
    s = add(client, platform="youtube", kind="search", value="hackathon")
    assert s["last_added"] == 1
    assert items(client)[0]["title"] == "Hackathon tips & tricks"


def test_errors_are_shown_not_crashing(client, fake_net):
    bad = add(client, platform="youtube", kind="channel", value="not-a-channel")
    assert "channel ID" in bad["last_error"]
    broken = add(client, platform="web", kind="rss", value="https://broken.example/x")
    assert "not a valid" in broken["last_error"]
    assert client.post("/api/sources", json={"platform": "reddit", "kind": "rss", "value": "x"}).status_code == 422
    assert client.post("/api/sync").json()["errors"] == 2


def test_duplicate_source_and_remove(client, fake_net):
    s = add(client, platform="web", kind="rss", value="https://blog.example/feed")
    assert client.post("/api/sources", json={"platform": "web", "kind": "rss",
                                             "value": "https://blog.example/feed"}).status_code == 409
    assert client.delete(f"/api/sources/{s['id']}").status_code == 204
    assert client.get("/api/sources").json() == []
    assert len(items(client)) == 1  # collected items stay


def test_entity_feed_refused(client, monkeypatch):
    evil = b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa">]><rss><channel></channel></rss>'
    make = lambda: httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, content=evil)))  # noqa: E731
    monkeypatch.setattr("app.api.sources.make_client", make)
    s = add(client, platform="web", kind="rss", value="https://evil.example/feed")
    assert "refused" in s["last_error"]
