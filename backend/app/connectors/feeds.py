"""YouTube (channel RSS + Data API search) and generic RSS/Atom feeds.

YouTube channels use YouTube's official public feed — no key needed.
Topic search needs a YouTube Data API v3 key (each search costs 100 of your 10,000 daily units).
"""
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html import unescape

import httpx

from app.connectors.base import ConnectorError, check
from app.core.config import settings
from app.models import Source
from app.schemas import ContentIn

NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015",
      "media": "http://search.yahoo.com/mrss/"}
UA = {"User-Agent": "ExInfo/0.2 (personal reader)"}
MAX_ITEMS = 25


def _strip_html(s: str | None) -> str:
    s = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", s or "", flags=re.S | re.I)
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def _date(s: str | None) -> datetime | None:
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        try:
            return parsedate_to_datetime(s)
        except (TypeError, ValueError):
            return None


def _parse_xml(content: bytes, what: str) -> ET.Element:
    if b"<!ENTITY" in content[:4096]:
        raise ConnectorError(f"{what}: feed uses XML entities, refused for safety")
    try:
        return ET.fromstring(content)
    except ET.ParseError:
        raise ConnectorError(f"{what}: not a valid RSS/Atom feed") from None


def parse_feed(content: bytes, platform: str, what: str) -> list[ContentIn]:
    root = _parse_xml(content, what)
    tag = root.tag.split("}")[-1].lower()
    if tag not in ("rss", "feed"):
        raise ConnectorError(f"{what}: not a valid RSS/Atom feed (got <{tag}>)")
    out: list[ContentIn] = []
    if root.tag.endswith("rss") or root.find("channel") is not None:  # RSS 2.0
        for it in root.iter("item"):
            link = (it.findtext("link") or "").strip()
            title = _strip_html(it.findtext("title"))
            body = _strip_html(it.findtext("description")) or title
            if not (title or body):
                continue
            out.append(ContentIn(platform=platform, external_id=(it.findtext("guid") or link or title)[:255],
                                 source_url=link or None, author=_strip_html(it.findtext("author")) or None,
                                 title=title[:500] or None, text=body[:50_000], published_at=_date(it.findtext("pubDate"))))
    else:  # Atom (YouTube uses this)
        for e in root.findall("a:entry", NS):
            link_el = e.find("a:link[@rel='alternate']", NS)
            if link_el is None:  # Elements without children are falsy, so no `or` here
                link_el = e.find("a:link", NS)
            link = link_el.get("href") if link_el is not None else None
            title = _strip_html(e.findtext("a:title", namespaces=NS))
            body = (_strip_html(e.findtext("media:group/media:description", namespaces=NS))
                    or _strip_html(e.findtext("a:summary", namespaces=NS))
                    or _strip_html(e.findtext("a:content", namespaces=NS)) or title)
            if not (title or body):
                continue
            vid = e.findtext("yt:videoId", namespaces=NS)
            out.append(ContentIn(platform=platform, external_id=(f"yt:{vid}" if vid else (e.findtext("a:id", namespaces=NS) or link or title))[:255],
                                 source_url=link, author=e.findtext("a:author/a:name", namespaces=NS),
                                 title=title[:500] or None, text=body[:50_000],
                                 published_at=_date(e.findtext("a:published", namespaces=NS) or e.findtext("a:updated", namespaces=NS))))
    return out[:MAX_ITEMS]


class YouTubeConnector:
    platform = "youtube"
    kinds = {"channel", "search"}

    def missing_config(self, kind: str) -> str | None:
        if kind == "search" and not settings.youtube_api_key:
            return "YOUTUBE_API_KEY in backend/.env (topic search only; channels work without it)"
        return None

    def fetch(self, source: Source, client: httpx.Client) -> list[ContentIn]:
        if source.kind == "channel":
            cid = source.value.strip().rstrip("/").split("/")[-1]
            if not re.fullmatch(r"UC[A-Za-z0-9_-]{22}", cid):
                raise ConnectorError("Use the channel ID (starts with 'UC', 24 chars). "
                                     "Find it on the channel's About page → Share → Copy channel ID.")
            r = client.get("https://www.youtube.com/feeds/videos.xml", params={"channel_id": cid}, headers=UA)
            check(r, "YouTube channel")
            return parse_feed(r.content, "youtube", "YouTube channel")

        r = client.get("https://www.googleapis.com/youtube/v3/search", params={
            "part": "snippet", "q": source.value, "type": "video", "order": "date",
            "maxResults": 15, "relevanceLanguage": "en", "key": settings.youtube_api_key})
        check(r, "YouTube search")
        out = []
        for it in r.json().get("items", []):
            vid, sn = it.get("id", {}).get("videoId"), it.get("snippet", {})
            if not vid:
                continue
            out.append(ContentIn(platform="youtube", external_id=f"yt:{vid}",
                                 source_url=f"https://www.youtube.com/watch?v={vid}",
                                 author=sn.get("channelTitle"), title=unescape(sn.get("title", ""))[:500],
                                 text=unescape(sn.get("description") or sn.get("title") or "(no description)"),
                                 published_at=_date(sn.get("publishedAt"))))
        return out


class RSSConnector:
    platform = "web"
    kinds = {"rss"}

    def missing_config(self, kind: str) -> str | None:
        return None

    def fetch(self, source: Source, client: httpx.Client) -> list[ContentIn]:
        url = source.value.strip()
        if not re.match(r"^https?://", url):
            raise ConnectorError("Feed URL must start with http:// or https://")
        r = client.get(url, headers=UA, follow_redirects=True)
        check(r, "Feed")
        return parse_feed(r.content[:5_000_000], "web", "Feed")
