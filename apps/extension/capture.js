// ExInfo capture for WhatsApp Web statuses and Instagram stories / home feed.
// Idle until you press Start (or "Capture this screen") in the ExInfo popup.
// Goes at a human pace, stops at your limit, shows a Stop badge, Esc stops too.
// Reads only text that's already on your screen: names, captions, text statuses,
// and the image descriptions the site itself provides. No logins, no hidden data.
(() => {
  if (window.__exinfoCapture) return;
  window.__exinfoCapture = true;

  const TEST = document.documentElement.dataset.exinfoTest === "1";
  const SITE = document.documentElement.dataset.exinfoSite
    || (location.hostname.includes("whatsapp") ? "whatsapp" : "instagram");
  const HARD_MAX = 60;
  const delay = () => (TEST ? 60 : 4000 + Math.random() * 4000);
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  const UI = new Set(["reply", "type a reply…", "type a reply...", "send", "like", "comment", "share", "save",
    "more", "follow", "following", "add a comment…", "add a comment...", "close", "mute", "pause", "play",
    "menu", "next", "previous", "suggested for you", "sponsored", "see translation", "reply to", "seen",
    "views", "options", "audio", "original audio", "verified", "liked by", "and", "others", "·", "•"]);
  const TIME_RE = /^(today|yesterday|just now)\b|^\d+\s*(s|m|h|d|w|min|mins|minutes?|hours?|days?|weeks?)( ago)?$|^\d{1,2}[:.]\d{2}\s*(am|pm)?$|\bat \d{1,2}[:.]\d{2}/i;

  const state = { running: false, captured: 0, limit: 20, note: "Idle", seen: new Set() };

  // ---------- helpers ----------
  function hash(s) { let h = 5381; for (let i = 0; i < s.length; i++) h = ((h << 5) + h + s.charCodeAt(i)) | 0; return (h >>> 0).toString(36); }
  function isShown(el) { const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0 && r.bottom > 0 && r.top < innerHeight; }
  function lines(el) {
    return (el.innerText || "").split("\n").map((l) => l.trim())
      .filter((l) => l.length > 1 && !UI.has(l.toLowerCase()) && !/^[\d,.]+[kKmM]?$/.test(l)
        && !/^view (all )?\d+ (comments|replies)/i.test(l) && !/^\d[\d,]* likes?$/i.test(l));
  }
  function bigImages(root, onScreenOnly = true) {
    return [...root.querySelectorAll("img")]
      .filter((i) => (!onScreenOnly || isShown(i)) && i.getBoundingClientRect().width >= 200);
  }
  function usefulAlt(img) {
    const a = (img?.alt || "").trim();
    return a && !/^(profile picture|photo|image|avatar)$/i.test(a) && !/profile picture/i.test(a) ? a : "";
  }
  function badge() {
    let b = document.getElementById("exinfo-badge");
    if (!b) {
      b = document.createElement("div");
      b.id = "exinfo-badge";
      b.style.cssText = "position:fixed;top:12px;right:12px;z-index:2147483647;background:#000;color:#fff;"
        + "border:1px solid #fff;border-radius:8px;padding:8px 12px;font:13px/1.4 system-ui,sans-serif;display:flex;gap:10px;align-items:center";
      const t = document.createElement("span"); t.id = "exinfo-badge-text";
      const s = document.createElement("button"); s.textContent = "Stop";
      s.style.cssText = "background:#000;color:#fff;border:1px solid #fff;border-radius:6px;padding:2px 8px;cursor:pointer;font:inherit";
      s.addEventListener("click", () => stop("Stopped by you"));
      b.append(t, s); document.documentElement.append(b);
    }
    b.querySelector("#exinfo-badge-text").textContent = `ExInfo · ${state.captured}/${state.limit} · ${state.note}`;
    b.style.display = state.running ? "flex" : "none";
  }
  function stop(why) { state.running = false; state.note = why; badge(); }
  addEventListener("keydown", (e) => { if (e.key === "Escape" && state.running) stop("Stopped by you"); }, true);

  async function send(item) {
    // A post's permanent link is its identity; otherwise hash what we read.
    const key = item.stableId ? hash(`${SITE}|${item.stableId}`)
      : hash(`${SITE}|${item.author || ""}|${item.text}|${item.image || ""}`);
    delete item.image; delete item.stableId;
    if (state.seen.has(key)) return "seen";
    state.seen.add(key);
    try {
      const res = await chrome.runtime.sendMessage({ type: "exinfo:item",
        item: { platform: SITE, external_id: `${SITE}:${key}`, ...item } });
      if (res?.ok) { state.captured++; return "new"; }
      if (res?.duplicate) return "dup";
      state.note = res?.error || "Backend error"; return "error";
    } catch { state.note = "Extension reloaded — refresh this tab"; return "error"; }
  }

  // ---------- WhatsApp Web status viewer ----------
  function waViewer() {
    // The status viewer is a full-screen layer with little text; the normal chat UI has lots.
    let el = document.elementFromPoint(innerWidth / 2, innerHeight / 2), best = null;
    while (el && el !== document.documentElement) {
      const r = el.getBoundingClientRect();
      if (r.width >= innerWidth * 0.85 && r.height >= innerHeight * 0.85) { best = el; break; }
      el = el.parentElement;
    }
    if (!best || lines(best).length > 25) return null;
    return best;
  }
  function waRead() {
    const v = waViewer();
    if (!v) return null;
    const ls = lines(v);
    const ti = ls.findIndex((l) => TIME_RE.test(l));
    const author = ti > 0 ? ls[ti - 1] : ls[0] || "Someone";
    const body = ls.filter((l, i) => i !== ti && l !== author).join("\n");
    const img = bigImages(v)[0];
    const hasVideo = [...v.querySelectorAll("video")].some(isShown);
    let text = body;
    if (!text) text = hasVideo ? "Shared a video status (no caption)." : img ? "Shared a photo status (no caption)." : "";
    if (!text) return null;
    return { author, title: `${author} · WhatsApp status`, text, content_type: "status",
      image: img?.currentSrc || img?.src || "", _when: ti >= 0 ? ls[ti] : null };
  }
  function waNext(v) {
    const btn = [...v.querySelectorAll("button,[role=button]")].find((b) => /next|forward/i.test(b.getAttribute("aria-label") || ""));
    if (btn) { btn.click(); return; }
    const opts = { key: "ArrowRight", code: "ArrowRight", keyCode: 39, bubbles: true };
    (document.activeElement || document.body).dispatchEvent(new KeyboardEvent("keydown", opts));
  }

  // ---------- Instagram stories ----------
  function igStoryRead() {
    if (!location.pathname.startsWith("/stories/") && !TEST_STORY()) return null;
    const root = document.querySelector("section") || document.body;
    const author = [...root.querySelectorAll("a[href^='/']")].map((a) => a.textContent.trim())
      .find((t) => /^[\w.]{2,30}$/.test(t)) || location.pathname.split("/")[2] || "Someone";
    const img = bigImages(root)[0];
    const alt = usefulAlt(img);
    const hasVideo = [...root.querySelectorAll("video")].some(isShown);
    const words = lines(root).filter((l) => l !== author && !TIME_RE.test(l) && !/^reply to /i.test(l));
    const parts = [];
    if (words.length) parts.push(words.join(" "));
    if (alt) parts.push(alt);
    if (!parts.length) parts.push(hasVideo ? "Shared a video story." : "Shared a photo story.");
    const t = root.querySelector("time[datetime]");
    return { author, title: `${author} · Instagram story`, text: parts.join("\n"), content_type: "story",
      published_at: t?.getAttribute("datetime") || null, source_url: location.href.split("?")[0],
      image: img?.currentSrc || img?.src || location.pathname };
  }
  function TEST_STORY() { return TEST && document.documentElement.dataset.exinfoPage === "story"; }
  function igStoryNext() {
    const btn = [...document.querySelectorAll("button,[role=button]")].find((b) => (b.getAttribute("aria-label") || "").toLowerCase() === "next");
    if (btn) { btn.click(); return true; }
    return false;
  }

  // ---------- Instagram home feed ----------
  function igPostRead(art) {
    const links = [...art.querySelectorAll("a[href^='/']")];
    const author = links.map((a) => a.textContent.trim()).find((t) => /^[\w.]{2,30}$/.test(t)) || "Someone";
    const link = links.find((a) => /\/(p|reel)\//.test(a.getAttribute("href")));
    const t = art.querySelector("time[datetime]");
    const alt = bigImages(art, false).map(usefulAlt).find(Boolean) || "";
    const caption = lines(art).filter((l) => l !== author && !TIME_RE.test(l) && !/^(reels?|follow)$/i.test(l)).join(" ").slice(0, 3000);
    const isSponsored = /sponsored/i.test(art.innerText || "");
    const text = [caption, alt].filter(Boolean).join("\n") || "Shared a post.";
    return { author, title: `${author} · Instagram post`, text, content_type: isSponsored ? "ad" : "post",
      source_url: link ? new URL(link.getAttribute("href"), "https://www.instagram.com").href : null,
      published_at: t?.getAttribute("datetime") || null, stableId: link?.getAttribute("href") || null };
  }

  // ---------- loops ----------
  async function runViewer(read, next) {
    let same = 0, lastKey = "";
    while (state.running && state.captured < state.limit) {
      const item = read();
      if (!item) { stop(state.captured ? "Viewer closed — done" : "Open a status/story first, then Start"); return; }
      const key = item.author + item.text + (item.image || "");
      if (key === lastKey) { if (++same >= 3) { stop("No more new items — done"); return; } }
      else { same = 0; lastKey = key; delete item._when; const r = await send(item); if (r === "error") { stop(state.note); return; } }
      badge();
      if (state.captured >= state.limit) break;
      await sleep(delay());
      if (!state.running) return;
      if (next() === false) { stop("Last story — done"); return; }
      await sleep(TEST ? 30 : 1200);
    }
    if (state.running) stop("Limit reached — done");
  }

  async function runFeed() {
    let idle = 0;
    while (state.running && state.captured < state.limit) {
      const before = state.captured;
      for (const art of [...document.querySelectorAll("article")].filter(isShown)) {
        if (!state.running || state.captured >= state.limit) break;
        const r = await send(igPostRead(art));
        if (r === "error") { stop(state.note); return; }
        badge();
      }
      idle = state.captured === before ? idle + 1 : 0;
      if (idle >= 4) { stop("No new posts — done"); return; }
      if (state.captured >= state.limit) break;
      await sleep(delay());
      if (!state.running) return;
      scrollBy({ top: innerHeight * 0.8, behavior: TEST ? "auto" : "smooth" });
      await sleep(TEST ? 30 : 1500);
    }
    if (state.running) stop("Limit reached — done");
  }

  function mode() {
    if (SITE === "whatsapp") return "wa";
    if (location.pathname.startsWith("/stories/") || TEST_STORY()) return "story";
    return "feed";
  }

  async function start(limit) {
    if (state.running) return;
    state.limit = Math.max(1, Math.min(HARD_MAX, Number(limit) || 20));
    state.captured = 0; state.running = true; state.note = "Capturing…"; badge();
    const m = mode();
    try {
      if (m === "wa") await runViewer(waRead, () => { const v = waViewer(); if (v) waNext(v); });
      else if (m === "story") await runViewer(igStoryRead, igStoryNext);
      else await runFeed();
    } catch (e) {
      stop(`Stopped: page layout not recognised (${e?.message || e}). Use "Copy page outline".`);
    }
    badge();
  }

  async function captureOnce() {
    const m = mode();
    if (m === "feed") {
      let n = 0;
      for (const art of [...document.querySelectorAll("article")].filter(isShown)) if ((await send(igPostRead(art))) === "new") n++;
      return n;
    }
    const item = m === "wa" ? waRead() : igStoryRead();
    if (!item) return 0;
    delete item._when;
    return (await send(item)) === "new" ? 1 : 0;
  }

  // Structure only (tags, roles, labels) — no message or post text — to help fix selectors.
  function outline() {
    const out = [];
    (function walk(el, d) {
      if (out.length > 400 || d > 14 || !(el instanceof Element)) return;
      if (!isShown(el) && el !== document.body) return;
      const a = ["role", "aria-label", "data-testid", "data-icon", "href"].map((k) => el.getAttribute(k) ? `${k}="${el.getAttribute(k).slice(0, 40)}"` : "").filter(Boolean).join(" ");
      const r = el.getBoundingClientRect();
      out.push(`${"  ".repeat(d)}<${el.tagName.toLowerCase()}${a ? " " + a : ""}> ${Math.round(r.width)}x${Math.round(r.height)}`);
      for (const c of el.children) walk(c, d + 1);
    })(document.body, 0);
    return `ExInfo outline · ${SITE} · ${mode()} · ${location.pathname.replace(/\/[^/]+\/?$/, "/…")}\n` + out.join("\n");
  }

  chrome.runtime.onMessage.addListener((msg, _sender, reply) => {
    if (msg.type === "exinfo:start") { start(msg.limit); reply({ ok: true, mode: mode() }); }
    else if (msg.type === "exinfo:stop") { stop("Stopped by you"); reply({ ok: true }); }
    else if (msg.type === "exinfo:status") reply({ running: state.running, captured: state.captured, limit: state.limit, note: state.note, mode: mode(), site: SITE });
    else if (msg.type === "exinfo:once") { captureOnce().then((n) => reply({ added: n })); return true; }
    else if (msg.type === "exinfo:outline") reply({ text: outline() });
    return false;
  });
})();
