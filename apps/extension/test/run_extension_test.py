"""Loads the real unpacked extension in Chrome and checks it against a running backend on :8000.
Run: python apps/extension/test/run_extension_test.py   (needs playwright + Chrome, backend running)"""
import tempfile
from playwright.sync_api import sync_playwright
import pathlib
EXT = str(pathlib.Path(__file__).resolve().parent.parent)
with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(tempfile.mkdtemp(), executable_path=__import__("shutil").which("google-chrome") or None,
        headless=False, args=["--headless=new", f"--disable-extensions-except={EXT}", f"--load-extension={EXT}"])
    sw = ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event("serviceworker", timeout=15000)
    ext_id = sw.url.split("/")[2]
    print("extension id:", ext_id)
    # 1) background -> backend (what WhatsApp/Instagram capture uses)
    pop = ctx.new_page(); pop.goto(f"chrome-extension://{ext_id}/popup.html")
    sent = pop.evaluate("""() => chrome.runtime.sendMessage({type:'exinfo:item', item:{platform:'whatsapp', author:'Priya',
        external_id:'whatsapp:test1', text:'Got the internship offer!', content_type:'status'}})""")
    print("capture via background:", sent)
    again = pop.evaluate("""() => chrome.runtime.sendMessage({type:'exinfo:item', item:{platform:'whatsapp', author:'Priya',
        external_id:'whatsapp:test1', text:'Got the internship offer!'}})""")
    print("same item again:", again)
    # 2) popup fetch (Send selected text path) — origin chrome-extension://
    code = pop.evaluate("""async () => (await fetch('http://localhost:8000/api/feed')).status""")
    print("popup reads feed:", code)
    # 3) digest toggle -> alarm
    pop.check("#digestOn"); pop.fill("#digestTime", "08:30"); pop.dispatch_event("#digestTime", "change"); pop.wait_for_timeout(500)
    alarm = sw.evaluate("() => chrome.alarms.get('exinfo-digest')")
    print("alarm:", alarm and {"period": alarm["periodInMinutes"], "scheduled": bool(alarm["scheduledTime"])})
    shown = pop.evaluate("() => chrome.runtime.sendMessage({type:'exinfo:test-digest'})")
    print("test digest:", shown)
    
    ctx.close()
