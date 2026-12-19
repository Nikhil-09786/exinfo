// ExInfo background: sends captured items to the backend, and shows the optional
// daily "what you missed" notification.
const DEFAULT_API = "http://localhost:8000";
const ALARM = "exinfo-digest";

async function apiBase() {
  const { api } = await chrome.storage.local.get("api");
  return (api || DEFAULT_API).replace(/\/$/, "");
}

// ---------- captured items from WhatsApp / Instagram ----------
chrome.runtime.onMessage.addListener((msg, _sender, reply) => {
  if (msg?.type === "exinfo:item") {
    (async () => {
      try {
        const res = await fetch(`${await apiBase()}/api/content`, {
          method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(msg.item),
        });
        if (res.status === 409) return reply({ duplicate: true });
        if (!res.ok) return reply({ error: `Backend said HTTP ${res.status}` });
        reply({ ok: true });
      } catch {
        reply({ error: "Can't reach ExInfo — is the backend running?" });
      }
    })();
    return true; // async reply
  }
  if (msg?.type === "exinfo:schedule") { schedule().then(() => reply({ ok: true })); return true; }
  if (msg?.type === "exinfo:test-digest") { notifyDigest(true).then((r) => reply(r)); return true; }
  return false;
});

// ---------- daily digest notification ----------
function nextAt(hhmm) {
  const [h, m] = (hhmm || "09:00").split(":").map(Number);
  const t = new Date();
  t.setHours(h, m, 0, 0);
  if (t <= new Date()) t.setDate(t.getDate() + 1);
  return t.getTime();
}

async function schedule() {
  const { digestOn, digestTime } = await chrome.storage.local.get(["digestOn", "digestTime"]);
  await chrome.alarms.clear(ALARM);
  if (digestOn) chrome.alarms.create(ALARM, { when: nextAt(digestTime), periodInMinutes: 24 * 60 });
}

async function notifyDigest(force = false) {
  try {
    const r = await fetch(`${await apiBase()}/api/digest?hours=24`);
    if (!r.ok) throw new Error();
    const d = await r.json();
    if (!d.total_new && !force) return { shown: false };
    const important = d.top.filter((i) => i.priority === "P0" || i.priority === "P1").length;
    const lines = [`${d.total_new} new · ${important} important · ${d.opportunities.length} opportunities`];
    const first = d.top[0];
    if (first) lines.push(`Top: ${(first.title || first.summary).slice(0, 90)}`);
    await chrome.notifications.create(`exinfo-${Date.now()}`, {
      type: "basic", iconUrl: "icons/icon128.png", title: "ExInfo · what you missed",
      message: lines.join("\n"), priority: 1,
    });
    return { shown: true };
  } catch {
    if (force) await chrome.notifications.create(`exinfo-err-${Date.now()}`, {
      type: "basic", iconUrl: "icons/icon128.png", title: "ExInfo", message: "Can't reach ExInfo. Is it running?" });
    return { shown: false, error: true };
  }
}

chrome.alarms.onAlarm.addListener((a) => { if (a.name === ALARM) notifyDigest(); });
chrome.notifications.onClicked.addListener(async (id) => {
  if (id.startsWith("exinfo-")) chrome.tabs.create({ url: `${await apiBase()}/#digest` });
  chrome.notifications.clear(id);
});
chrome.runtime.onInstalled.addListener(schedule);
chrome.runtime.onStartup.addListener(schedule);
