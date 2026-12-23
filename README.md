# AI Signal Engine

An automated, two-stage AI developer news and research curation pipeline. It collects ~150 daily items across engineering blogs, Hacker News, and arXiv, applies deterministic filtering with per-source diversity caps, scores survivors with **Gemini 3.5 Flash-Lite** using few-shot feedback calibration, persists history in **Supabase**, and delivers a minimal dark-mode daily brief via **Gmail**.

---

## Why I Built This

General AI news feeds are flooded with policy debates, hype threads, and off-topic announcements. I wanted a zero-maintenance, decoupled pipeline focused strictly on **AI engineering, inference systems, model releases, and agentic tooling**—with a built-in feedback loop so the scoring rubric adapts to what I actually find useful over time.

---

## Architecture

```text
collectors/ (7 sources)
  ├── Curated AI Blogs: Hugging Face, OpenAI News, Google AI, Simon Willison, Latent Space
  └── Aggregators:      Hacker News (filtered), arXiv cs.AI
          │
          ▼
engine/filter.py (Stage 1 — Deterministic)
  ├── 14-day URL deduplication (Supabase)
  ├── Strict blocklist (non-builder noise)
  ├── Two-tier allowlist (trusted_sources bypass keyword gate)
  ├── Build-proof priority boost
  └── Per-source caps + round-robin interleaving
          │
          ▼
engine/scorer.py (Stage 2 — Gemini 3.5 Flash-Lite)
  ├── 10-point AI-developer rubric (relevance, actionability, novelty, effort)
  ├── Few-shot calibration from Supabase feedback (useful vs. noise)
  └── Rate-limit pacing (max_items_per_run: 14, sleep_seconds: 4.0)
          │
          ▼
db/supabase_client.py ──► PostgreSQL persistence & seen-URL state
          │
          ▼
notifiers/ (Decoupled delivery adapters)
  ├── ConsoleNotifier
  └── EmailNotifier (minimal dark-mode Substack-style HTML + plain-text fallback)
```

---


## Project Structure

```text
signal-engine/
├── collectors/
│   ├── arxiv.py
│   ├── hackernews.py        
│   └── rss.py
├── db/
│   └── supabase_client.py   # Deduplication, upsert, and feedback retrieval
├── engine/
│   ├── filter.py            # Stage 1 deterministic filter & round-robin capper
│   └── scorer.py            # Stage 2 Gemini Flash-Lite rubric scorer
├── notifiers/
│   ├── base.py
│   ├── console.py
│   └── email_notifier.py    
├── config.yaml              # Sources, trusted_sources, caps, allow/blocklists, thresholds
├── main.py                  # Pipeline orchestrator
├── models.py                # Signal dataclass
└── rate.py                  # Interactive CLI for rating scored items
```

---


## Setup & Installation


Clone the repository:
```text
git clone https://github.com/sakshamkr98/Signal-engine
cd signal-engine
```

Create and activate a virtual environment:
```text
# Windows (PowerShell)
python -m venv .venv
.venv\Scripts\Activate.ps1
```
```text
# macOS / Linux
python -m venv .venv
source .venv/bin/activate
```

---

### Install dependencies:
```text
pip install -r requirements.txt
```


Configure environment variables:
Create a .env file in the project root with the following keys:

```text
GEMINI_API_KEY=your_gemini_api_key
SUPABASE_URL=your_supabase_project_url
SUPABASE_SERVICE_ROLE_KEY=your_service_role_key
EMAIL_ADDRESS=your_gmail_address
EMAIL_APP_PASSWORD=your_gmail_app_password
EMAIL_TO=recipient_email_address
```

---

### How to Run

Run the full pipeline
```text
python main.py
```

---

## This will:

1. Connect to Supabase and load URLs seen in the last 14 days.

2. Collect raw signals from all enabled sources in config.yaml.

3. Run Stage 1 deterministic filtering, deduplication, and round-robin capping.

4. Load recent useful / noise feedback from Supabase and score survivors with Gemini 3.5 Flash-Lite.

5. Save scored items to Supabase and send the dark-mode Signal Brief email 
 (when at least one item meets the digest threshold).

6. Calibrate scoring with feedback.


After reading your daily brief, run:
```text
python rate.py
```

Mark unrated items as useful or noise.
Those votes are stored in Supabase and automatically injected into the Gemini prompt on future runs.

---

## Current V2 Defaults (config.yaml)

Scoring model: gemini-3.5-flash-lite

Thresholds: Instant >= 9 | Digest 7–8 | Dropped < 7

Rate limiting: max_items_per_run: 14, sleep_seconds: 4.0

Deduplication window: 14 days

Active notifiers: console, email.

---