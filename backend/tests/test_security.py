EXT = "chrome-extension://abcdefghijklmnopabcdefghijklmnop"


def test_other_websites_cannot_read_or_change_data(client):
    evil = {"Origin": "https://evil.example"}
    assert client.get("/api/feed", headers=evil).status_code == 403
    assert client.delete("/api/preferences", headers=evil).status_code == 403
    assert client.post("/api/content", headers=evil, json={"platform": "web", "text": "spam"}).status_code == 403
    # Pages opened from a file / sandboxed iframe send Origin: null — no changes allowed
    assert client.post("/api/sync", headers={"Origin": "null"}).status_code == 403


def test_dns_rebinding_host_is_blocked(client):
    assert client.get("/api/feed", headers={"Host": "attacker.example"}).status_code == 403
    assert client.get("/api/health", headers={"Host": "localhost:8000"}).status_code == 200
    assert client.get("/api/health", headers={"Host": "127.0.0.1:8000"}).status_code == 200


def test_dashboard_and_extension_still_work(client):
    same = {"Host": "localhost:8000", "Origin": "http://localhost:8000"}
    assert client.post("/api/content", headers=same, json={"platform": "web", "text": "hello"}).status_code == 201
    r = client.post("/api/content", headers={"Origin": EXT}, json={"platform": "web", "text": "from extension"})
    assert r.status_code == 201
    assert r.headers.get("access-control-allow-origin") == EXT
    pre = client.options("/api/content", headers={"Origin": EXT, "Access-Control-Request-Method": "POST",
                                                  "Access-Control-Request-Headers": "content-type"})
    assert pre.status_code == 200
    # No Origin header at all (curl, scripts on your own machine) is fine
    assert client.get("/api/feed").status_code == 200


def test_cors_never_wildcard(client):
    r = client.get("/api/health", headers={"Origin": EXT})
    assert r.headers.get("access-control-allow-origin") == EXT
    r = client.get("/api/health", headers={"Origin": "https://evil.example"})
    assert r.status_code == 403 and "access-control-allow-origin" not in r.headers
