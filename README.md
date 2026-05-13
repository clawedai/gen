# gen — SP33D Multi-Platform Scraper

Multi-platform scraping desktop app with integrated enrichment pipeline.

## What It Does

- **Instagram / LinkedIn / Reddit / Twitter / Facebook scraping** — post comments, profile data via cookie API or Playwright browser automation
- **Session management** — save and reuse browser sessions per platform
- **Data storage** — all scraped data stored in Supabase
- **Results viewer** — filter enriched vs unenriched comments, view history in Watchlist
- **Enrichment pipeline** — LLM-powered prospect enrichment

## Tech Stack

- **UI:** PySide6 (Python desktop GUI)
- **Scraping:** instaloader, PRAW, twscrape, Facebook Page Scraper, Playwright
- **Enrichment:** DiscoveryEngine + Extractor + ContactExtractor
- **Database:** Supabase (PostgreSQL via REST API)
- **HTTP:** httpx

## Setup

```bash
pip install PySide6 httpx instaloader playwright python-dotenv praw twscrape
playwright install chromium
python scraper_desktop.py
```

## Platforms

| Platform | Cookie API | Playwright |
|----------|-----------|------------|
| Instagram | ✅ GraphQL | ✅ Browser Agent |
| LinkedIn | ✅ Voyager API | ✅ Headless Chromium |
| Reddit | ✅ PRAW | — |
| Twitter/X | ✅ twscrape | — |
| Facebook | ✅ Page Scraper | — |

## Enrichment

The \`enrichment/\` package provides: DiscoveryEngine → Extractor → ContactExtractor.

## Database

Requires Supabase project. Set environment variables:
```
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_SERVICE_KEY=your_service_key
```
