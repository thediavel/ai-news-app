"""Fetch raw items from RSS feeds and Hacker News (all free, no keys)."""
from __future__ import annotations

import html
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from typing import Any

import feedparser
import httpx

from .models import RawItem

log = logging.getLogger(__name__)

USER_AGENT = "AINewsDigestBot/0.1 (+https://example.com/bot)"
TIMEOUT = httpx.Timeout(20.0)
_TAG_RE = re.compile(r"<[^>]+>")
_IMG_RE = re.compile(r'<img[^>]+src="([^"]+)"', re.I)


def clean_text(raw: str, limit: int = 1200) -> str:
    text = html.unescape(_TAG_RE.sub(" ", raw or ""))
    return re.sub(r"\s+", " ", text).strip()[:limit]


def _entry_time(entry: Any) -> datetime | None:
    for key in ("published_parsed", "updated_parsed"):
        t = entry.get(key)
        if t:
            return datetime(*t[:6], tzinfo=timezone.utc)
    return None


def _entry_image(entry: Any) -> str | None:
    for key in ("media_content", "media_thumbnail"):
        for m in entry.get(key) or []:
            if m.get("url"):
                return m["url"]
    for link in entry.get("links") or []:
        if link.get("rel") == "enclosure" and str(link.get("type", "")).startswith("image"):
            return link.get("href")
    body = entry.get("summary", "") or ""
    for c in entry.get("content") or []:
        body += c.get("value", "")
    m = _IMG_RE.search(body)
    return m.group(1) if m else None


def parse_feed(content: bytes | str, feed_cfg: dict, since: datetime) -> list[RawItem]:
    parsed = feedparser.parse(content)
    items: list[RawItem] = []
    for e in parsed.entries:
        published = _entry_time(e)
        if not published or published < since or not e.get("link") or not e.get("title"):
            continue
        items.append(
            RawItem(
                title=clean_text(e.title, 300),
                url=e.link,
                source=feed_cfg["name"],
                published_at=published,
                description=clean_text(e.get("summary", "")),
                image_url=_entry_image(e),
                source_weight=float(feed_cfg.get("weight", 1.0)),
                ai_only_source=bool(feed_cfg.get("ai_only", False)),
            )
        )
    return items


def fetch_rss(client: httpx.Client, feed_cfg: dict, since: datetime) -> list[RawItem]:
    try:
        resp = client.get(feed_cfg["url"])
        resp.raise_for_status()
    except httpx.HTTPError as exc:
        log.warning("feed %s failed: %s", feed_cfg["name"], exc)
        return []
    items = parse_feed(resp.content, feed_cfg, since)
    log.info("feed %-28s %3d items", feed_cfg["name"], len(items))
    return items


def fetch_hackernews(client: httpx.Client, cfg: dict, since: datetime) -> list[RawItem]:
    """Use the public Algolia HN search API for recent AI stories."""
    seen: set[str] = set()
    items: list[RawItem] = []
    for q in cfg.get("queries", []):
        try:
            resp = client.get(
                "https://hn.algolia.com/api/v1/search",
                params={
                    "query": q,
                    "tags": "story",
                    "numericFilters": f"created_at_i>{int(since.timestamp())},points>={cfg.get('min_points', 30)}",
                    "hitsPerPage": 50,
                },
            )
            resp.raise_for_status()
        except httpx.HTTPError as exc:
            log.warning("HN query %r failed: %s", q, exc)
            continue
        for hit in resp.json().get("hits", []):
            url = hit.get("url")
            if not url or url in seen:
                continue
            seen.add(url)
            items.append(
                RawItem(
                    title=clean_text(hit.get("title", ""), 300),
                    url=url,
                    source="Hacker News",
                    published_at=datetime.fromtimestamp(hit["created_at_i"], tz=timezone.utc),
                    source_weight=float(cfg.get("weight", 1.0)),
                    hn_points=int(hit.get("points") or 0),
                    hn_comments=int(hit.get("num_comments") or 0),
                )
            )
    log.info("feed %-28s %3d items", "Hacker News", len(items))
    return items


def fetch_all(config: dict, lookback_hours: int = 36) -> list[RawItem]:
    since = datetime.now(timezone.utc) - timedelta(hours=lookback_hours)
    with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT, follow_redirects=True) as client:
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda f: fetch_rss(client, f, since), config.get("rss", [])))
        hn_cfg = config.get("hackernews") or {}
        if hn_cfg.get("enabled"):
            results.append(fetch_hackernews(client, hn_cfg, since))
    return [item for batch in results for item in batch]
