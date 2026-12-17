// Sends captured items to the ExInfo backend. Lives in the extension, not the page,
// so Instagram/WhatsApp page security rules don't block it.
const DEFAULT_API = "http://localhost:8000";

chrome.runtime.onMessage.addListener((msg, _sender, reply) => {
  if (msg?.type !== "exinfo:item") return false;
  (async () => {
    const { api } = await chrome.storage.local.get("api");
    const base = (api || DEFAULT_API).replace(/\/$/, "");
    try {
      const res = await fetch(`${base}/api/content`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(msg.item),
      });
      if (res.status === 409) return reply({ duplicate: true });
      if (!res.ok) return reply({ error: `Backend said HTTP ${res.status}` });
      reply({ ok: true });
    } catch {
      reply({ error: "Can't reach ExInfo — is the backend running?" });
    }
  })();
  return true; // async reply
});
