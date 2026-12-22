import os
from datetime import datetime, timedelta, timezone

from dotenv import load_dotenv
from supabase import Client, create_client

from models import Signal

load_dotenv(override=True)


def get_client() -> Client:
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    if not url or not key:
        raise ValueError(
            "SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY is missing in .env."
        )
    return create_client(url, key)


def get_seen_urls(client: Client, days: int = 14) -> set[str]:
    """Return normalized URLs seen within the last `days` days."""
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    response = (
        client.table("items")
        .select("url")
        .gte("created_at", cutoff)
        .execute()
    )
    rows = response.data or []
    return {row["url"].strip().rstrip("/").lower() for row in rows if row.get("url")}


def upsert_signals(
    client: Client,
    signals: list[Signal],
    instant_threshold: int = 9,
    digest_threshold: int = 7,
) -> int:
    """Persist scored signals (including dropped low-scorers) to prevent re-scoring."""
    if not signals:
        return 0

    rows = []
    for s in signals:
        score = s.score or 0
        if score >= instant_threshold:
            status = "instant"
        elif score >= digest_threshold:
            status = "digest"
        else:
            status = "dropped"

        rows.append(
            {
                "url": s.url.strip(),
                "title": s.title,
                "source": s.source,
                "raw_text": s.raw_text,
                "published_at": s.published_at,
                "score": s.score,
                "category": s.category,
                "has_code": bool(s.has_code),
                "one_line_takeaway": s.one_line_takeaway,
                "why_it_matters": s.why_it_matters,
                "matched_tags": s.matched_tags or [],
                "status": status,
            }
        )

    client.table("items").upsert(rows, on_conflict="url").execute()
    return len(rows)


def get_recent_feedback(client: Client, limit_per_vote: int = 5) -> dict[str, list[dict]]:
    """Fetch last N useful and noise items for Milestone 5 few-shot prompt tuning."""
    result = {"useful": [], "noise": []}
    for vote_type in ("useful", "noise"):
        resp = (
            client.table("feedback")
            .select("vote, items(title, source, one_line_takeaway, score)")
            .eq("vote", vote_type)
            .order("created_at", desc=True)
            .limit(limit_per_vote)
            .execute()
        )
        result[vote_type] = [
            row["items"] for row in (resp.data or []) if row.get("items")
        ]
    return result