from app.intelligence.classifier import classify, content_hash, summarize

QUOTE_IG = {"platform": "instagram", "author": "quotes_a", "text": "Believe in yourself. Never give up. #motivation"}
QUOTE_X = {"platform": "x", "author": "quotes_b", "text": "Dream big and hustle hard, success is a mindset."}
INTERN = {"platform": "linkedin", "author": "co", "title": "Internship",
          "text": "We're hiring AI research interns for 5G wireless work. Apply now, internship closes soon."}


def post(client, body):
    r = client.post("/api/content", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def feed(client, **params):
    return {i["id"]: i for i in client.get("/api/feed", params={"include_suppressed": True, **params}).json()}


def test_classifier_basics():
    assert classify(QUOTE_IG["text"]) == "motivational"
    assert classify(INTERN["text"]) == "career"
    assert classify("Use code SAVE50 for 50% off, buy now") == "promotional"
    assert summarize("a" * 10) == "a" * 10
    assert content_hash("Hello  World!") == content_hash("hello world")


def test_useful_content_outranks_fluff(client):
    q = post(client, QUOTE_IG)
    i = post(client, INTERN)
    f = feed(client)
    assert f[i["id"]]["score"] > f[q["id"]]["score"]
    assert f[i["id"]]["priority"] == "P1"


def test_global_dislike_applies_on_every_platform(client):
    ig = post(client, QUOTE_IG)
    x = post(client, QUOTE_X)
    before = feed(client)[x["id"]]["score"]

    r = client.post(f"/api/content/{ig['id']}/feedback", json={"feedback_type": "dislike", "scope": "global"})
    assert r.status_code == 200 and r.json()["explicit"] is True

    after = feed(client)[x["id"]]
    assert after["score"] < before  # learned on Instagram, applied on X
    assert after["priority"] in ("P4", "SUPPRESSED")
    assert any("global preference" in w for w in after["why"])


def test_single_dislike_is_gentle_repeat_is_stronger(client):
    a = post(client, QUOTE_IG)
    r1 = client.post(f"/api/content/{a['id']}/feedback", json={"feedback_type": "dislike", "scope": "platform"}).json()
    r2 = client.post(f"/api/content/{a['id']}/feedback", json={"feedback_type": "dislike", "scope": "platform"}).json()
    assert r1["strength"] < 0.3
    assert r2["strength"] > r1["strength"] and r2["hits"] == 2


def test_hide_single_post_only(client):
    a = post(client, QUOTE_IG)
    b = post(client, QUOTE_X)
    client.post(f"/api/content/{a['id']}/feedback", json={"feedback_type": "dislike", "scope": "single_item"})
    f = feed(client)
    assert f[a["id"]]["priority"] == "SUPPRESSED"
    assert f[b["id"]]["priority"] != "SUPPRESSED"
    assert a["id"] not in {i["id"] for i in client.get("/api/feed").json()}  # hidden from default feed


def test_contextual_exception(client):
    """A motivational caption on a relevant career post isn't buried as hard."""
    q = post(client, QUOTE_IG)
    client.post(f"/api/content/{q['id']}/feedback", json={"feedback_type": "dislike", "scope": "global"})
    mixed = post(client, {"platform": "instagram", "author": "friend",
                          "text": "Never give up, believe in yourself! Mindset is everything. Hustle. "
                                  "Grind. Got my AI internship offer today."})
    item = feed(client)[mixed["id"]]
    if item["category"] == "motivational":
        assert any("Penalty halved" in w for w in item["why"])
        assert item["priority"] != "SUPPRESSED"


def test_undo_restores(client):
    q = post(client, QUOTE_IG)
    before = feed(client)[q["id"]]["score"]
    rule = client.post(f"/api/content/{q['id']}/feedback", json={"feedback_type": "dislike", "scope": "global"}).json()
    assert client.delete(f"/api/preferences/{rule['id']}").status_code == 204
    assert abs(feed(client)[q["id"]]["score"] - before) < 1e-6


def test_save_and_search_and_duplicates(client):
    a = post(client, INTERN)
    dup = post(client, {**INTERN, "platform": "x"})
    assert client.post(f"/api/content/{a['id']}/save").json()["saved"] is True
    assert list(feed(client, saved=True)) == [a["id"]]
    assert dup["id"] in feed(client, q="5G")
    assert any("Repeat" in w for w in feed(client)[dup["id"]]["why"])


def test_validation(client):
    assert client.post("/api/content", json={"platform": "myspace", "text": "x"}).status_code == 422
    assert client.post("/api/content", json={"platform": "x", "text": ""}).status_code == 422
    assert client.post("/api/content/nope/save").status_code == 404
