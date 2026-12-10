import json
from datetime import datetime, timezone
from pathlib import Path

import yaml

from ainews.pipeline import build_feed, load_fixtures, publish
from ainews.rank import canonical_url, prefilter

ROOT = Path(__file__).resolve().parent.parent
NOW = datetime(2026, 12, 10, 6, 0, tzinfo=timezone.utc)


def _candidates():
    config = yaml.safe_load((ROOT / "feeds.yaml").read_text())
    return prefilter(load_fixtures(ROOT / "tests" / "fixtures", config), NOW)


def test_canonical_url_strips_tracking():
    assert canonical_url("http://www.x.com/a/?utm_source=rss&id=2") == "https://x.com/a?id=2"


def test_filters_non_ai_and_merges_duplicates():
    cands = _candidates()
    titles = [c.title for c in cands]
    assert not any("keyboards" in t for t in titles)          # non-AI item dropped
    gpt = [c for c in cands if "GPT-6" in c.title]
    assert len(gpt) == 1 and gpt[0].also_covered_by            # two sources merged
    assert cands[0] is gpt[0]                                  # coverage ranks it first


def test_heuristic_feed_and_publish(tmp_path):
    feed = build_feed(_candidates(), use_ai=False, now=NOW)
    assert feed.ranking == "heuristic"
    assert [i.rank for i in feed.items] == list(range(1, len(feed.items) + 1))
    assert all(i.summary and i.category for i in feed.items)
    publish(feed, tmp_path, NOW)
    latest = json.loads((tmp_path / "latest.json").read_text())
    assert latest["date"] == "2026-12-10" and len(latest["items"]) == 4
    assert json.loads((tmp_path / "index.json").read_text())["dates"] == ["2026-12-10"]


def test_ai_stage_merges_assessments(monkeypatch):
    from ainews import ai

    def fake_assess(client, batch):
        out = []
        for c in batch:
            is_policy = "EU" in c.title
            out.append(ai.Assessment(
                id=c.id, relevance=9, importance=10 if is_policy else 3,
                category="Policy & Safety" if is_policy else "Products & Launches",
                headline=c.title[:90], summary="Claude summary " + c.id,
            ))
        return out

    monkeypatch.setattr(ai, "_safe_assess", fake_assess)
    monkeypatch.setattr(ai.anthropic, "Anthropic", lambda: None)
    feed = build_feed(_candidates(), use_ai=True, now=NOW)
    assert feed.ranking == "ai"
    assert "EU" in feed.items[0].title                     # AI importance reorders
    assert all(i.summary.startswith("Claude summary") for i in feed.items)
