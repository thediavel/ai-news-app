"""Optional AI stage: Claude scores importance and writes the card summaries.

Runs only when Anthropic credentials are available (ANTHROPIC_API_KEY or an
`ant auth login` profile). Without them the pipeline falls back to heuristic
ranking and extractive summaries, so it always produces a feed.
"""
from __future__ import annotations

import logging
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Literal

import anthropic
from pydantic import BaseModel, Field

from .models import Candidate

log = logging.getLogger(__name__)

MODEL = os.environ.get("AINEWS_MODEL", "claude-opus-5-5")
EFFORT = os.environ.get("AINEWS_EFFORT", "low")  # routine summarization; raise if quality lags
BATCH_SIZE = 20

Category = Literal[
    "Models & Research", "Products & Launches", "Business & Funding", "Policy & Safety",
    "Hardware & Compute", "Open Source", "Tools & Developers", "Society & Culture",
]


class Assessment(BaseModel):
    id: str
    relevance: int = Field(description="0-10: how squarely this is AI news (0 = not about AI)")
    importance: int = Field(description="0-10: how much an AI-curious professional should care today")
    category: Category
    headline: str = Field(description="Clear, non-clickbait headline, max 90 characters")
    summary: str = Field(description="Neutral 55-65 word summary of the facts in the source text")


class BatchResult(BaseModel):
    items: list[Assessment]


SYSTEM = """You are the editor of a daily AI news digest shown as short swipeable cards, \
like Inshorts. For every story you are given, return one assessment.

- relevance: is this genuinely about AI/ML (models, products, research, companies, policy, \
chips for AI)? Generic tech or business news that only mentions AI in passing scores low.
- importance: weigh real-world impact, novelty and how widely it matters. Major model \
releases, big funding or policy moves score high; listicles, opinion fluff, minor updates \
and promotional posts score low.
- headline: rewrite the title to be clear and factual, max 90 characters.
- summary: 55-65 words, plain English, only facts present in the provided text. No hype, \
no speculation, no "In a move..." openers. If the text is thin, summarize what is known.
Return every id you were given, exactly once."""


def ai_available() -> bool:
    """True when some Anthropic credential is configured (the client itself only
    fails at request time, so check the usual sources up front)."""
    if os.environ.get("AINEWS_DISABLE_AI"):
        return False
    if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        return True
    return (Path.home() / ".config" / "anthropic").is_dir()  # `ant auth login` profile


def _story_block(c: Candidate) -> str:
    covered = f"\nAlso covered by: {', '.join(c.also_covered_by)}" if c.also_covered_by else ""
    hn = f"\nHacker News: {c.hn_points} points, {c.hn_comments} comments" if c.hn_points else ""
    return (
        f"<story id=\"{c.id}\">\nTitle: {c.title}\nSource: {c.source}{covered}{hn}\n"
        f"Published: {c.published_at.isoformat()}\nText: {c.description or '(no description)'}\n</story>"
    )


def _assess_batch(client: anthropic.Anthropic, batch: list[Candidate]) -> list[Assessment]:
    prompt = "Assess these stories:\n\n" + "\n\n".join(_story_block(c) for c in batch)
    response = client.beta.messages.parse(
        model=MODEL,
        max_tokens=16000,
        system=SYSTEM,
        messages=[{"role": "user", "content": prompt}],
        output_config={"effort": EFFORT},
        output_format=BatchResult,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",  # re-run on a fallback model if the request is declined
    )
    if response.stop_reason == "refusal" or response.parsed_output is None:
        log.warning("batch declined or unparsable (stop_reason=%s); using heuristics for it", response.stop_reason)
        return []
    return response.parsed_output.items


def enrich(candidates: list[Candidate], max_candidates: int = 220) -> int:
    """Score + summarize the top heuristic candidates in place. Returns # enriched."""
    pool = candidates[:max_candidates]
    batches = [pool[i : i + BATCH_SIZE] for i in range(0, len(pool), BATCH_SIZE)]
    client = anthropic.Anthropic()
    by_id = {c.id: c for c in pool}
    enriched = 0
    with ThreadPoolExecutor(max_workers=4) as ex:
        for results in ex.map(lambda b: _safe_assess(client, b), batches):
            for a in results:
                c = by_id.get(a.id)
                if c is None:
                    continue
                c.ai_score = 0.35 * a.relevance + 0.65 * a.importance if a.relevance >= 5 else 0.0
                c.category = a.category
                c.title = a.headline or c.title
                c.summary = a.summary
                enriched += 1
    log.info("AI enriched %d of %d candidates", enriched, len(pool))
    return enriched


def _safe_assess(client: anthropic.Anthropic, batch: list[Candidate]) -> list[Assessment]:
    try:
        return _assess_batch(client, batch)
    except anthropic.APIError as exc:
        log.warning("AI batch failed (%s); using heuristics for it", exc)
        return []
