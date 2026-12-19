"""End-to-end check of capture.js against fake WhatsApp/Instagram pages.
Needs: backend running on http://localhost:8002 with an empty DB, and playwright + Chrome.
Run:  python apps/extension/test/run_capture_test.py
"""
import json, pathlib, sys, urllib.error, urllib.request
from playwright.sync_api import sync_playwright

API = "http://localhost:8002"
CAPTURE = (pathlib.Path(__file__).parent.parent / "capture.js").read_text()

# Like the real extension: the page hands items to the background, which posts them.
# Here "background" is Python (page.expose_function), so the page itself never calls the API.
STUB = """
window.chrome = { runtime: {
  sendMessage: async (m) => JSON.parse(await window.__bg(JSON.stringify(m.item))),
  onMessage: { addListener(fn) { window.__exinfo = (msg) => new Promise(res => { if (!fn(msg, {}, res)) {} }); } } } };
"""


def background_post(item_json: str) -> str:
    req = urllib.request.Request(f"{API}/api/content", data=item_json.encode(), method="POST",
                                 headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req)
        return json.dumps({"ok": True})
    except urllib.error.HTTPError as e:
        return json.dumps({"duplicate": True} if e.code == 409 else {"error": f"HTTP {e.code}"})

WA = """<html data-exinfo-test="1" data-exinfo-site="whatsapp"><body style="margin:0">
<div id="app">%s</div>
<div id="viewer" style="position:fixed;inset:0;background:#111;color:#fff">
  <div id="who">Rahul</div><div id="when">today at 5:32 pm</div>
  <div id="txt">Reached Manali! Snow everywhere</div><img id="img" style="width:0;height:0">
  <input placeholder="Type a reply…"><button aria-label="Next" onclick="nxt()">›</button>
</div>
<script>
const S = [["Rahul","today at 5:33 pm","",true],["Priya","today at 6:10 pm","Placement offer from a 5G startup!!",false]];
let i = 0;
function nxt(){ if (i >= S.length) { document.getElementById('viewer').remove(); return; }
  const [n,t,x,img] = S[i++]; who.textContent=n; when.textContent=t; txt.textContent=x;
  const im = document.getElementById('img'); im.style.width = img ? '400px' : '0'; im.style.height = img ? '300px' : '0';
  if (img) im.src = 'data:image/gif;base64,R0lGODlhAQABAAAAACw=#' + i; }
</script></body></html>""" % "".join(f"<div>Chat {n}</div>" for n in range(60))

STORY = """<html data-exinfo-test="1" data-exinfo-site="instagram" data-exinfo-page="story"><body>
<section><header><a href="/neha.travels/">neha.travels</a><time datetime="2026-12-17T09:00:00Z">2h</time></header>
<img id="im" alt="Photo by Neha on December 17, 2026. May be an image of 2 people, mountain and snow." style="width:400px;height:600px">
<button aria-label="Next" id="nx">›</button></section>
<script>
let k = 0;
nx.onclick = () => { k++; if (k === 1) { im.alt = "May be an image of food and text that says 'best momos in town'"; }
  else { nx.remove(); } };
</script></body></html>"""

FEED = """<html data-exinfo-test="1" data-exinfo-site="instagram"><body>%s</body></html>""" % "".join(
    f"""<article style="height:700px;border:1px solid"><header><a href="/user{n}/">user{n}</a></header>
    <img alt="May be an image of laptop and text" style="width:470px;height:400px">
    <a href="/p/POST{n}/"><time datetime="2026-12-1{n}T10:00:00Z">{n}d</time></a>
    <div>Like</div><div>{n*10} likes</div><span>user{n} caption number {n}: new AI internship tips #ai</span>
    <div>View all 12 comments</div></article>""" for n in range(1, 6))


def run(b, html, limit):
    pg = b.new_page(viewport={"width": 1000, "height": 800})
    pg.expose_function("__bg", background_post)
    pg.set_content(html)
    pg.add_script_tag(content=STUB)
    pg.add_script_tag(content=CAPTURE)
    pg.evaluate(f"window.__exinfo({{type:'exinfo:start', limit:{limit}}})")
    pg.wait_for_function("window.__exinfo({type:'exinfo:status'}).then(s => (window.__s = s)) && window.__s && !window.__s.running", timeout=20000, polling=200)
    return pg.evaluate("window.__exinfo({type:'exinfo:status'})")


def feed():
    return json.load(urllib.request.urlopen(f"{API}/api/feed?include_suppressed=true"))


ok = True
def check(cond, msg):
    global ok
    print(("PASS " if cond else "FAIL ") + msg); ok &= bool(cond)

with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome")
    s = run(b, WA, 10)
    items = [i for i in feed() if i["platform"] == "whatsapp"]
    check(s["captured"] == 3 and "done" in s["note"], f"WhatsApp: 3 statuses then stopped ({s})")
    texts = " | ".join(i["summary"] for i in items)
    check("Manali" in texts and "photo status" in texts and "Placement offer" in texts, "WhatsApp: text, photo and caption captured")
    check({i["author"] for i in items} == {"Rahul", "Priya"}, f"WhatsApp: author names read {[i['author'] for i in items]}")

    s = run(b, STORY, 10)
    items = [i for i in feed() if i["platform"] == "instagram"]
    check(s["captured"] == 2, f"IG stories: 2 captured ({s})")
    check(any("mountain and snow" in i["summary"] for i in items) and all(i["author"] == "neha.travels" for i in items), "IG stories: alt text + author")

    s = run(b, FEED, 3)
    posts = [i for i in feed() if i["platform"] == "instagram" and "post" in (i["title"] or "")]
    check(s["captured"] == 3 and "Limit" in s["note"], f"IG feed: stops at limit 3 ({s})")
    check(all("/p/POST" in i["source_url"] for i in posts) and all("likes" not in i["summary"] for i in posts), "IG feed: link kept, UI clutter removed")
    s = run(b, FEED, 10)
    check(s["captured"] == 2, f"IG feed: rerun only adds the 2 unseen posts ({s})")
    print("sample:", posts[0]["summary"] if posts else None)
    b.close()

sys.exit(0 if ok else 1)
