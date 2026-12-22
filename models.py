from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional


@dataclass
class Signal:
    title: str
    url: str
    source: str          # e.g., "hackernews", "arxiv_cs.AI", "rss_cloudflare"
    raw_text: str        # summary, abstract, or HN metadata
    published_at: str    # ISO-8601 UTC timestamp string

    # Populated later by engine/scorer.py (Milestone 2)
    score: Optional[int] = None
    category: Optional[str] = None
    has_code: Optional[bool] = None
    one_line_takeaway: Optional[str] = None
    why_it_matters: Optional[str] = None
    matched_tags: list[str] = field(default_factory=list)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()