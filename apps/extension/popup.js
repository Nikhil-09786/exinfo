// ExInfo popup. Nothing runs on a page until you click a button here.

const $ = (id) => document.getElementById(id);

const PLATFORMS = {
  "x.com": "x", "twitter.com": "x", "reddit.com": "reddit", "youtube.com": "youtube",
  "instagram.com": "instagram", "facebook.com": "facebook", "linkedin.com": "linkedin",
  "web.whatsapp.com": "whatsapp",
};

function platformFor(url) {
  try {
    const u = new URL(url);
    if (u.hostname === "web.whatsapp.com") return "whatsapp";
    return PLATFORMS[u.hostname.replace(/^www\.|^m\.|^old\./, "")] || "web";
  } catch { return "web"; }
}

function status(t) { $("status").textContent = t; }

chrome.storage.local.get(["api", "limit"]).then(({ api, limit }) => {
  if (api) $("api").value = api;
  if (limit) $("limit").value = limit;
});
$("api").addEventListener("change", () => chrome.storage.local.set({ api: $("api").value.trim() }));
$("limit").addEventListener("change", () => chrome.storage.local.set({ limit: Number($("limit").value) }));

// ---------- any page: send selection / page ----------
function grab(mode) {
  if (mode === "selection") return { text: String(window.getSelection() || "").trim(), title: document.title };
  const main = document.querySelector("main, article, [role=main]") || document.body;
  const text = (main.innerText || "").replace(/\n{3,}/g, "\n\n").trim().slice(0, 50000);
  return { text, title: document.title };
}

async function activeTab() {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  return tab;
}

async function send(mode) {
  const tab = await activeTab();
  if (!tab?.id || !/^https?:/.test(tab.url || "")) return status("Can't read this page.");
  status("Reading…");
  const [{ result }] = await chrome.scripting.executeScript({ target: { tabId: tab.id }, func: grab, args: [mode] });
  if (!result?.text) return status(mode === "selection" ? "Select some text first." : "No text found.");

  const api = $("api").value.trim().replace(/\/$/, "");
  status("Sending to ExInfo…");
  try {
    const res = await fetch(`${api}/api/content`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ platform: platformFor(tab.url), source_url: tab.url, title: result.title.slice(0, 500), text: result.text }),
    });
    if (res.status === 409) return status("Already in ExInfo.");
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const item = await res.json();
    status(`Saved · ${item.category} · ${item.priority}`);
    $("preview").hidden = false;
    $("preview").textContent = item.summary;
  } catch (e) {
    status(`Couldn't reach ExInfo at ${api} (${e.message}). Is the backend running?`);
  }
}

$("sendSelection").addEventListener("click", () => send("selection"));
$("sendPage").addEventListener("click", () => send("page"));
$("openDash").addEventListener("click", () => chrome.tabs.create({ url: $("api").value.trim() }));

// ---------- WhatsApp / Instagram auto-capture ----------
let tabId = null;

async function ask(msg) {
  try { return await chrome.tabs.sendMessage(tabId, msg); }
  catch { $("capStatus").textContent = "Reload this tab once (the extension was installed after it opened)."; return null; }
}

async function refresh() {
  const s = await ask({ type: "exinfo:status" });
  if (!s) return;
  const where = { wa: "WhatsApp statuses", story: "Instagram stories", feed: "Instagram feed" }[s.mode];
  $("capTitle").textContent = `Auto-capture · ${where}`;
  $("capHint").textContent = {
    wa: "Open Status, click the first status you want, then press Start.",
    story: "Open the first story, then press Start. It goes through the following ones.",
    feed: "On your home feed, press Start. It scrolls and captures each post.",
  }[s.mode];
  $("capWarn").textContent = s.mode === "feed"
    ? "Instagram doesn't allow automated scrolling. Keep limits small to avoid your account being limited."
    : "Friends will see you viewed their " + (s.mode === "wa" ? "status." : "story.")
      + (s.site === "instagram" ? " Instagram doesn't allow automation — keep limits small." : "");
  $("capStatus").textContent = `${s.running ? "Running" : "Not running"} · ${s.captured}/${s.limit} · ${s.note}`;
  $("start").disabled = s.running;
  $("stop").disabled = !s.running;
}

(async () => {
  const tab = await activeTab();
  const p = tab?.url ? platformFor(tab.url) : "web";
  if (p !== "whatsapp" && p !== "instagram") return;
  tabId = tab.id;
  $("capture").hidden = false;
  await refresh();
  setInterval(refresh, 1000);
})();

$("start").addEventListener("click", async () => {
  const limit = Math.max(1, Math.min(60, Number($("limit").value) || 20));
  await ask({ type: "exinfo:start", limit });
  refresh();
});
$("stop").addEventListener("click", async () => { await ask({ type: "exinfo:stop" }); refresh(); });
$("once").addEventListener("click", async () => {
  const r = await ask({ type: "exinfo:once" });
  if (r) $("capStatus").textContent = r.added ? `Captured ${r.added} new item(s).` : "Nothing new on screen.";
});
$("outline").addEventListener("click", async () => {
  const r = await ask({ type: "exinfo:outline" });
  if (!r) return;
  await navigator.clipboard.writeText(r.text);
  $("capStatus").textContent = "Outline copied (structure only, no messages). Use it to update the selectors.";
});

// ---------- daily digest notification ----------
chrome.storage.local.get(["digestOn", "digestTime"]).then(({ digestOn, digestTime }) => {
  $("digestOn").checked = !!digestOn;
  if (digestTime) $("digestTime").value = digestTime;
});
async function saveDigest() {
  await chrome.storage.local.set({ digestOn: $("digestOn").checked, digestTime: $("digestTime").value || "09:00" });
  await chrome.runtime.sendMessage({ type: "exinfo:schedule" });
  status($("digestOn").checked ? `Daily digest on at ${$("digestTime").value}.` : "Daily digest off.");
}
$("digestOn").addEventListener("change", saveDigest);
$("digestTime").addEventListener("change", saveDigest);
$("testDigest").addEventListener("click", async () => {
  const r = await chrome.runtime.sendMessage({ type: "exinfo:test-digest" });
  status(r?.shown ? "Notification sent." : "Couldn't show it — is ExInfo running?");
});
