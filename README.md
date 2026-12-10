# AI Daily — top 100 AI news stories, Inshorts-style

An iOS app (SwiftUI) that shows the day's top 100 AI stories as short, swipeable
cards, fed by a Python pipeline that pulls curated sources and ranks/summarizes
them with Claude.

## Architecture

```
┌──────────────── Daily job (GitHub Actions cron, 00:30 UTC) ────────────────┐
│                                                                            │
│  1. Fetch      14 RSS feeds + Hacker News (Algolia API)   free, no keys    │
│  2. Filter     AI keyword filter for general-tech feeds                    │
│  3. Dedupe     canonical URL + fuzzy title match; merged stories record    │
│                "also covered by" (strong importance signal)                │
│  4. Heuristic  source weight × recency + cross-coverage + HN points        │
│  5. AI stage   top ~220 → Claude (batches of 20, structured output):       │
│     (optional) relevance, importance, category, headline, 60-word summary  │
│  6. Rank       0.6 × AI score + 0.4 × heuristic → top 100                  │
│  7. Publish    latest.json, daily/YYYY-MM-DD.json, index.json (30 days)    │
└──────────────────────────────┬─────────────────────────────────────────────┘
                               │ static JSON on GitHub Pages (or any CDN/S3)
                               ▼
┌──────────────────────── iOS app (SwiftUI, iOS 17+) ────────────────────────┐
│  FeedService: network → disk cache → bundled sample (works offline)        │
│  FeedView: vertical paging cards · category filter · pull to refresh       │
│  NewsCardView: image, headline, summary, source, read in Safari, save,     │
│  share · BookmarksView: saved stories                                      │
└────────────────────────────────────────────────────────────────────────────┘
```

Why static JSON: the list changes once a day and is the same for every user, so
there is no server to run, it caches perfectly on a CDN, and it costs nothing.
A real API (FastAPI etc.) only becomes worth it for per-user features
(personalization, push targeting, accounts).

If no Anthropic credentials are configured the pipeline still publishes a feed,
using heuristic ranking and the source's own description as the summary.

## Layout

```
backend/
  feeds.yaml            curated sources and weights (edit freely)
  ainews/fetch.py       RSS + Hacker News fetchers
  ainews/rank.py        AI filter, dedupe, heuristic scoring
  ainews/ai.py          Claude ranking + summaries (structured output)
  ainews/pipeline.py    CLI entry point, publishing
  tests/                offline tests with fixture feeds
.github/workflows/daily-digest.yml   cron job → gh-pages
ios/
  project.yml           XcodeGen spec
  AINews/               SwiftUI sources + Resources/SampleFeed.json
```

## Run the pipeline locally

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m pytest -q tests                        # offline tests
python -m ainews.pipeline --no-ai --out ../public  # live feeds, heuristic only
ant auth login   # or: export ANTHROPIC_API_KEY=...
python -m ainews.pipeline --out ../public          # with Claude ranking/summaries
```

Settings: `AINEWS_MODEL` (default `claude-opus-5-5`), `AINEWS_EFFORT` (default `low`).
Rough cost with Claude: about 220 stories a day in 11 requests; check current
pricing before enabling it on the cron job.

## Run the iOS app

```bash
cd ios
brew install xcodegen && xcodegen generate
open AINews.xcodeproj
```

Set `AppConfig.feedURL` in `ios/AINews/AppConfig.swift` to your published
`latest.json`. Until then the app shows the bundled sample feed.

## Publishing (GitHub Pages)

1. Push this folder to a GitHub repo.
2. Optional: add an `ANTHROPIC_API_KEY` repository secret for the Claude stage.
3. Run the "Daily AI digest" workflow once (Actions → Run workflow).
4. Settings → Pages → deploy from the `gh-pages` branch.
5. Feed URL: `https://<user>.github.io/<repo>/latest.json`.

## Next steps

- Push notifications for the morning digest (APNs).
- Article images: fetch `og:image` for stories whose feed has none.
- Widgets and a "yesterday / archive" view using `index.json`.
- Personalization by category once there is a user base.
