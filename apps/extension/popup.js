// ExInfo popup. Reads page content ONLY when the user clicks a button (activeTab).
// No background monitoring, no credentials, no auto-scrolling.

const $ = (id) => document.getElementById(id);

const PLATFORMS = {
  "x.com": "x", "twitter.com": "x", "reddit.com": "reddit", "youtube.com": "youtube",
  "instagram.com": "instagram", "facebook.com": "facebook", "linkedin.com": "linkedin",
};

function platformFor(url) {
  try {
    const host = new URL(url).hostname.replace(/^www\.|^m\.|^old\./, "");
    return PLATFORMS[host] || "web";
  } catch { return "web"; }
}

function status(t) { $("status").textContent = t; }

chrome.storage.local.get("api").then(({ api }) => { if (api) $("api").value = api; });
$("api").addEventListener("change", () => chrome.storage.local.set({ api: $("api").value.trim() }));

// Runs inside the page. Returns plain text only.
function grab(mode) {
  if (mode === "selection") return { text: String(window.getSelection() || "").trim(), title: document.title };
  const main = document.querySelector("main, article, [role=main]") || document.body;
  const text = (main.innerText || "").replace(/\n{3,}/g, "\n\n").trim().slice(0, 50000);
  return { text, title: document.title };
}

async function send(mode) {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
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
