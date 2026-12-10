"""Daily pipeline: fetch -> filter/dedupe -> rank (heuristic + optional AI) -> publish JSON.

Usage:
    python -m ainews.pipeline --out ../public            # live run
    python -m ainews.pipeline --fixtures tests/fixtures  # offline run from saved feeds
"""
from __future__ import annotations

import argparse
import json
import logging
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

from . import ai
from .fetch import fetch_all, parse_feed
from .models import Candidate, DailyFeed, NewsItem
from .rank import prefilter

log = logging.getLogger("ainews")
TOP_N = 100
KEEP_DAYS = 30
HERE = Path(__file__).resolve().parent.parent

KEYWORD_CATEGORIES = [
    ("Policy & Safety", r"regulat|law|policy|senate|congress|eu ai act|safety|lawsuit|copyright|ban"),
    ("Business & Funding", r"rais|funding|valuation|acqui|ipo|revenue|invest|layoff|deal"),
    ("Hardware & Compute", r"chip|gpu|nvidia|tpu|data ?center|semiconductor|compute"),
    ("Open Source", r"open[- ]source|open weights|hugging ?face|github"),
    ("Models & Research", r"model|paper|research|benchmark|arxiv|study|gpt|claude|gemini|llama"),
    ("Products & Launches", r"launch|release|rolls? out|announc|app|feature|update"),
]


def fallback_category(c: Candidate) -> str:
    text = f"{c.title} {c.description[:300]}".lower()
    for name, pattern in KEYWORD_CATEGORIES:
        if re.search(pattern, text):
            return name
    return "Products & Launches"


def fallback_summary(c: Candidate, max_words: int = 60) -> str:
    words = (c.description or c.title).split()
    text = " ".join(words[:max_words])
    return text + ("…" if len(words) > max_words else "")


def final_score(c: Candidate, max_h: float) -> float:
    h = c.heuristic_score / max_h if max_h else 0.0
    if c.ai_score is None:
        return h
    return 0.6 * (c.ai_score / 10) + 0.4 * h


def build_feed(candidates: list[Candidate], use_ai: bool, now: datetime) -> DailyFeed:
    if use_ai:
        ai.enrich(candidates)
    max_h = max((c.heuristic_score for c in candidates), default=1.0)
    ranked = sorted(candidates, key=lambda c: final_score(c, max_h), reverse=True)
    if use_ai:  # drop stories Claude judged not to be AI news
        ranked = [c for c in ranked if c.ai_score is None or c.ai_score > 0]
    items = [
        NewsItem(
            id=c.id,
            rank=i + 1,
            title=c.title,
            summary=c.summary or fallback_summary(c),
            url=c.url,
            source=c.source,
            published_at=c.published_at,
            image_url=c.image_url,
            category=c.category or fallback_category(c),
            also_covered_by=c.also_covered_by,
        )
        for i, c in enumerate(ranked[:TOP_N])
    ]
    return DailyFeed(
        date=now.strftime("%Y-%m-%d"),
        generated_at=now,
        ranking="ai" if use_ai else "heuristic",
        items=items,
    )


def publish(feed: DailyFeed, out_dir: Path, now: datetime) -> None:
    daily_dir = out_dir / "daily"
    daily_dir.mkdir(parents=True, exist_ok=True)
    payload = feed.model_dump_json(indent=2)
    (daily_dir / f"{feed.date}.json").write_text(payload)
    (out_dir / "latest.json").write_text(payload)

    cutoff = (now - timedelta(days=KEEP_DAYS)).strftime("%Y-%m-%d")
    for old in daily_dir.glob("*.json"):
        if old.stem < cutoff:
            old.unlink()
    dates = sorted((p.stem for p in daily_dir.glob("*.json")), reverse=True)
    (out_dir / "index.json").write_text(json.dumps({"latest": feed.date, "dates": dates}, indent=2))
    log.info("published %d items to %s", len(feed.items), out_dir)


def load_fixtures(fixtures: Path, config: dict) -> list:
    """Parse saved feed XML files named after the feed (e.g. techcrunch-ai.xml)."""
    by_slug = {re.sub(r"[^a-z0-9]+", "-", f["name"].lower()).strip("-"): f for f in config["rss"]}
    since = datetime(1970, 1, 1, tzinfo=timezone.utc)
    raw = []
    for path in sorted(fixtures.glob("*.xml")):
        cfg = by_slug.get(path.stem, {"name": path.stem, "weight": 1.0})
        raw.extend(parse_feed(path.read_bytes(), cfg, since))
    return raw


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--config", type=Path, default=HERE / "feeds.yaml")
    p.add_argument("--out", type=Path, default=HERE.parent / "public")
    p.add_argument("--fixtures", type=Path, help="read saved feeds instead of fetching")
    p.add_argument("--lookback-hours", type=int, default=48)
    p.add_argument("--no-ai", action="store_true", help="skip the Claude stage")
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    config = yaml.safe_load(args.config.read_text())
    now = datetime.now(timezone.utc)
    raw = load_fixtures(args.fixtures, config) if args.fixtures else fetch_all(config, args.lookback_hours)
    candidates = prefilter(raw, now)
    log.info("%d raw items -> %d unique AI candidates", len(raw), len(candidates))

    use_ai = not args.no_ai and ai.ai_available()
    if not use_ai:
        log.info("AI stage off: heuristic ranking + extractive summaries")
    feed = build_feed(candidates, use_ai, now)
    publish(feed, args.out, now)


if __name__ == "__main__":
    main()
