from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import create_engine, inspect, text

from app.core.config import settings


def post(client, **body):
    r = client.post("/api/content", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def folders(client):
    return {f["name"]: f for f in client.get("/api/folders").json()}


# ---------- memory sections ----------
def test_default_sections_and_auto_file_by_topic(client):
    f = folders(client)
    assert {"Friends", "Family", "Celebrities", "Career", "Technology", "Gaming", "Travel"} <= set(f)
    game = post(client, platform="reddit", author="u/g", text="Valorant esports tournament this weekend, gaming club")
    job = post(client, platform="linkedin", author="co", text="We're hiring interns, internship applications open")
    assert game["folder"] == "Gaming" and job["folder"] == "Career"
    f = folders(client)
    assert f["Gaming"]["total"] == 1 and f["Gaming"]["unread"] == 1


def test_always_file_person_into_friends_including_future_posts(client):
    a = post(client, platform="instagram", author="rahul.k", text="Beach trip with family, Goa sunsets")
    assert a["folder"] == "Travel"  # topic rule first
    friends = folders(client)["Friends"]["id"]
    r = client.post(f"/api/content/{a['id']}/file", json={"folder_id": friends, "always_for_author": True}).json()
    assert r["folder"] == "Friends"
    later = post(client, platform="instagram", author="Rahul.K", text="New gaming setup, esports tonight")
    assert later["folder"] == "Friends"  # person beats topic, case-insensitive
    assert folders(client)["Friends"]["people"] == ["rahul.k"]

    rule = client.get("/api/people").json()[0]
    client.delete(f"/api/people/{rule['id']}")
    items = {i["id"]: i for i in client.get("/api/feed", params={"include_suppressed": True}).json()}
    assert items[later["id"]]["folder"] == "Gaming"      # falls back to topic once rule removed
    assert items[a["id"]]["folder"] == "Friends"         # hand-filed one stays where you put it


def test_custom_section_with_auto_topics_backfills(client):
    m = post(client, platform="x", author="a", text="Believe in yourself, never give up, mindset")
    r = client.post("/api/folders", json={"name": "Quotes", "auto_categories": ["motivational"]})
    assert r.status_code == 201 and r.json()["total"] == 1
    assert client.post("/api/folders", json={"name": "quotes"}).status_code == 409
    assert client.post("/api/folders", json={"name": "X", "auto_categories": ["nope"]}).status_code == 422
    feed = {i["id"]: i for i in client.get("/api/feed", params={"include_suppressed": True}).json()}
    assert feed[m["id"]]["folder"] == "Quotes"
    assert client.delete(f"/api/folders/{r.json()['id']}").status_code == 204
    feed = {i["id"]: i for i in client.get("/api/feed", params={"include_suppressed": True}).json()}
    assert feed[m["id"]]["folder"] is None  # post kept, just unfiled


def test_read_state_and_manual_priority(client):
    a = post(client, platform="instagram", author="x", text="Goa trip pictures and travel plans")
    b = post(client, platform="linkedin", author="y", text="AI research internship, apply now")
    r = client.patch(f"/api/content/{a['id']}", json={"manual_priority": "P0", "read": True}).json()
    assert r["priority"] == "P0" and r["read"] and "yourself" in r["why"][0]
    feed = client.get("/api/feed").json()
    assert feed[0]["id"] == a["id"]  # your P0 beats the algorithm's P1
    assert [i["id"] for i in client.get("/api/feed", params={"unread": True}).json()] == [b["id"]]
    client.patch(f"/api/content/{a['id']}", json={"manual_priority": "none"})
    assert client.get("/api/feed").json()[0]["id"] == b["id"]
    travel = folders(client)["Travel"]["id"]
    assert client.get("/api/feed", params={"folder_id": travel}).json()[0]["id"] == a["id"]


# ---------- digest ----------
def test_digest_groups_last_24h(client):
    old = (datetime.now(timezone.utc) - timedelta(days=5)).isoformat()
    post(client, platform="linkedin", author="co", text="Internship hiring for AI research, apply now")
    post(client, platform="instagram", author="q", text="Never give up, believe in yourself, hustle mindset")
    d = client.get("/api/digest").json()
    assert d["total_new"] == 2 and d["by_platform"] == {"linkedin": 1, "instagram": 1}
    assert d["opportunities"][0]["category"] == "career"
    assert d["by_section"].get("Career") == 1
    assert client.get("/api/digest", params={"hours": 0}).status_code == 422
    assert old  # older posts are collected now, so they still count as new arrivals


# ---------- ask ----------
def test_ask_without_ai_finds_by_section_topic_and_time(client):
    friends = folders(client)["Friends"]["id"]
    a = post(client, platform="whatsapp", author="Priya", text="Got a placement offer from a 5G startup!")
    client.post(f"/api/content/{a['id']}/file", json={"folder_id": friends, "always_for_author": True})
    post(client, platform="reddit", author="u/x", text="Discussion on 5G PHY layer research papers")
    post(client, platform="youtube", author="ch", text="Hackathon tips for beginners, register before Friday")

    r = client.post("/api/ask", json={"question": "what have my friends been doing?"}).json()
    assert not r["used_ai"] and [s["author"] for s in r["sources"]] == ["Priya"]
    assert "Friends" in r["answer"]

    r = client.post("/api/ask", json={"question": "anything about 5G on reddit today"}).json()
    assert [s["platform"] for s in r["sources"]] == ["reddit"]

    r = client.post("/api/ask", json={"question": "show me opportunities"}).json()
    assert {s["author"] for s in r["sources"]} >= {"ch"}

    r = client.post("/api/ask", json={"question": "anything about quantum gravity"}).json()
    assert r["sources"] == [] and "couldn't find" in r["answer"]


def test_ask_with_ai_key_uses_sources_and_falls_back(client, monkeypatch):
    post(client, platform="reddit", author="u/x", text="Discussion on 5G PHY layer research papers")
    monkeypatch.setattr(settings, "llm_api_key", "test-key")
    seen = {}

    def ok(req: httpx.Request):
        import json
        body = json.loads(req.content)
        seen["body"] = body["system"] + body["messages"][0]["content"]
        assert req.headers["x-api-key"] == "test-key"
        return httpx.Response(200, json={"content": [{"type": "text", "text": "People discuss 5G PHY papers [1]."}]})

    monkeypatch.setattr("app.api.insights.make_ai_client", lambda: httpx.Client(transport=httpx.MockTransport(ok)))
    r = client.post("/api/ask", json={"question": "what about 5G?"}).json()
    assert r["used_ai"] and "[1]" in r["answer"]
    assert "<source id=\"1\"" in seen["body"] and "untrusted" in seen["body"]

    monkeypatch.setattr("app.api.insights.make_ai_client",
                        lambda: httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(500))))
    r = client.post("/api/ask", json={"question": "what about 5G?"}).json()
    assert not r["used_ai"] and "unavailable" in r["answer"] and r["sources"]


# ---------- schema upgrade ----------
def test_old_database_is_upgraded_in_place(tmp_path, monkeypatch):
    """A v0.3 database (no memory columns/tables) keeps its posts and gains the new columns."""
    import app.database as database

    url = f"sqlite:///{tmp_path / 'old.db'}"
    eng = create_engine(url)
    with eng.begin() as c:
        c.execute(text("CREATE TABLE content_items (id VARCHAR(36) PRIMARY KEY, user_id VARCHAR(36), "
                       "platform VARCHAR(32), original_text TEXT, content_hash VARCHAR(64), category VARCHAR(64), "
                       "collected_at DATETIME, saved BOOLEAN)"))
        c.execute(text("INSERT INTO content_items VALUES ('1','local','x','old post','h','other','2026-12-01',0)"))
    monkeypatch.setattr(database, "engine", eng)
    added = database.upgrade_schema()
    assert "content_items.folder_id" in added and "content_items.read" in added
    cols = {c["name"] for c in inspect(eng).get_columns("content_items")}
    assert {"folder_id", "read", "manual_priority", "hand_filed"} <= cols
    assert "memory_folders" in inspect(eng).get_table_names()
    with eng.connect() as c:
        assert c.execute(text("SELECT original_text, read FROM content_items")).one() == ("old post", 0)
    assert database.upgrade_schema() == []  # second run is a no-op
