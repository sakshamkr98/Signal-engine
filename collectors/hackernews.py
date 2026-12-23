from datetime import datetime, timedelta, timezone

import httpx

from models import Signal

SKIP_PREFIXES = ("ask hn:", "tell hn:", "poll:")


def fetch_hackernews(
    min_points: int = 100,
    lookback_hours: int = 24,
    max_results: int = 40,
) -> list[Signal]:
    cutoff = datetime.now(timezone.utc) - timedelta(hours=lookback_hours)
    cutoff_ts = int(cutoff.timestamp())

    url = "https://hn.algolia.com/api/v1/search_by_date"
    params = {
        "tags": "story",
        "numericFilters": f"created_at_i>{cutoff_ts},points>={min_points}",
        "hitsPerPage": max_results,
    }

    try:
        response = httpx.get(url, params=params, timeout=15)
        response.raise_for_status()
        hits = response.json().get("hits", [])
    except Exception as exc:
        print(f"   [WARN] Hacker News fetch failed: {exc}")
        return []

    signals: list[Signal] = []
    for hit in hits:
        title = (hit.get("title") or "").strip()
        if not title:
            continue

        # 1. Drop opinion / meta threads
        if title.lower().startswith(SKIP_PREFIXES):
            continue

        # 2. Enforce min_points explicitly as a safety check
        points = hit.get("points") or 0
        if points < min_points:
            continue

        # 3. Skip posts with no external link unless it's a Show HN with text
        story_url = (hit.get("url") or "").strip()
        object_id = hit.get("objectID")
        hn_discussion = f"https://news.ycombinator.com/item?id={object_id}"
        if not story_url:
            if title.lower().startswith("show hn:"):
                story_url = hn_discussion
            else:
                continue

        num_comments = hit.get("num_comments") or 0
        story_text = (hit.get("story_text") or "").strip()
        raw_text = (
            f"Points: {points} | Comments: {num_comments} | "
            f"HN: {hn_discussion} {story_text}"
        ).strip()

        created_at = hit.get("created_at")
        published_at = (
            datetime.fromisoformat(created_at.replace("Z", "+00:00"))
            if created_at
            else None
        )

        signals.append(
            Signal(
                source="hackernews",
                title=title,
                url=story_url,
                raw_text=raw_text,
                published_at=published_at,
            )
        )

    return signals