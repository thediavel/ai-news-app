"""Filtering, de-duplication and the free heuristic ranking stage."""
from __future__ import annotations

import hashlib
import math
import re
from datetime import datetime, timezone
from difflib import SequenceMatcher
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from .models import Candidate, RawItem

AI_KEYWORDS = [
    r"\bai\b", r"artificial intelligence", r"machine learning", r"\bml\b", r"deep learning",
    r"\bllms?\b", r"language model", r"neural", r"\bgpt", r"chatgpt", r"openai", r"anthropic",
    r"claude", r"gemini", r"deepmind", r"\bllama\b", r"mistral", r"hugging ?face", r"nvidia",
    r"transformer", r"diffusion", r"generative", r"\bagents?\b", r"copilot", r"robotics?",
    r"computer vision", r"reinforcement learning", r"\bagi\b", r"inference", r"fine-?tun",
    r"chatbot", r"xai\b", r"grok", r"perplexity", r"midjourney", r"\bgpus?\b",
]
_AI_RE = re.compile("|".join(AI_KEYWORDS), re.I)
_TRACKING_PARAMS = {"ref", "fbclid", "gclid", "mc_cid", "mc_eid", "cmpid", "source"}
_WORD_RE = re.compile(r"[a-z0-9]+")
_STOP = {"the", "a", "an", "to", "of", "in", "on", "for", "and", "is", "with", "its", "it", "at", "by", "as", "new"}


def canonical_url(url: str) -> str:
    parts = urlsplit(url.strip())
    query = [(k, v) for k, v in parse_qsl(parts.query) if not k.lower().startswith("utm_") and k.lower() not in _TRACKING_PARAMS]
    host = parts.netloc.lower().removeprefix("www.")
    path = parts.path.rstrip("/") or "/"
    return urlunsplit(("https", host, path, urlencode(query), ""))


def item_id(url: str) -> str:
    return hashlib.sha1(canonical_url(url).encode()).hexdigest()[:16]


def is_ai_related(item: RawItem) -> bool:
    if item.ai_only_source:
        return True
    return bool(_AI_RE.search(f"{item.title} {item.description[:400]}"))


def _title_tokens(title: str) -> set[str]:
    return {w for w in _WORD_RE.findall(title.lower()) if w not in _STOP}


def _same_story(a: str, b: str) -> bool:
    ta, tb = _title_tokens(a), _title_tokens(b)
    if not ta or not tb:
        return False
    jaccard = len(ta & tb) / len(ta | tb)
    return jaccard >= 0.6 or SequenceMatcher(None, a.lower(), b.lower()).ratio() >= 0.85


def dedupe(items: list[RawItem]) -> list[Candidate]:
    """Merge items with the same canonical URL or near-identical titles.

    The highest-weight source becomes the primary; others go to also_covered_by.
    Cross-source coverage is a strong importance signal used in scoring.
    """
    items = sorted(items, key=lambda i: (-i.source_weight, -i.hn_points))
    by_url: dict[str, Candidate] = {}
    stories: list[Candidate] = []
    for it in items:
        key = canonical_url(it.url)
        match = by_url.get(key)
        if match is None:
            match = next((s for s in stories if _same_story(s.title, it.title)), None)
        if match is not None:
            if it.source != match.source and it.source not in match.also_covered_by:
                match.also_covered_by.append(it.source)
            match.hn_points = max(match.hn_points, it.hn_points)
            match.hn_comments = max(match.hn_comments, it.hn_comments)
            match.image_url = match.image_url or it.image_url
            if len(it.description) > len(match.description):
                match.description = it.description
            by_url[key] = match
            continue
        cand = Candidate(id=item_id(it.url), **it.model_dump())
        by_url[key] = cand
        stories.append(cand)
    return stories


def heuristic_score(c: Candidate, now: datetime | None = None) -> float:
    now = now or datetime.now(timezone.utc)
    age_h = max(0.0, (now - c.published_at).total_seconds() / 3600)
    recency = math.exp(-age_h / 24)  # ~0.37 after a day
    coverage = math.log2(1 + len(c.also_covered_by))  # 0, 1, 1.58, 2 ...
    hn = math.log10(1 + c.hn_points) / 3 + math.log10(1 + c.hn_comments) / 6
    keyword_hits = len(_AI_RE.findall(c.title))
    return round(c.source_weight * (1 + recency) + 1.5 * coverage + hn + 0.2 * min(keyword_hits, 3), 4)


def prefilter(raw: list[RawItem], now: datetime | None = None) -> list[Candidate]:
    relevant = [r for r in raw if is_ai_related(r)]
    candidates = dedupe(relevant)
    for c in candidates:
        c.heuristic_score = heuristic_score(c, now)
    candidates.sort(key=lambda c: c.heuristic_score, reverse=True)
    return candidates
