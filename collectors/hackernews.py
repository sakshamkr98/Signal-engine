from datetime import datetime, timedelta, timezone
import httpx

from models import Signal

HN_API_URL = "https://hn.algolia.com/api/v1/search_by_date"


def fetch_hackernews(min_points: int = 100, lookback_hours: int = 24, max_results: int = 50) -> list[Signal]:
    cutoff = datetime.now(timezone.utc) - timedelta(hours=lookback_hours)
    cutoff_unix = int(cutoff.timestamp())

    params = {
        "tags": "story",
        "numericFilters": f"points>{min_points},created_at_i>{cutoff_unix}",
        "hitsPerPage": max_results,
    }

    response = httpx.get(HN_API_URL, params=params, timeout=15)
    response.raise_for_status()
    hits = response.json().get("hits", [])

    signals: list[Signal] = []
    for hit in hits:
        title = (hit.get("title") or "").strip()
        object_id = hit.get("objectID")
        # Fallback to HN discussion URL if the story has no external link (e.g., Ask HN)
        url = hit.get("url") or f"https://news.ycombinator.com/item?id={object_id}"
        points = hit.get("points", 0)
        num_comments = hit.get("num_comments", 0)
        story_text = (hit.get("story_text") or "").strip()
        published_at = hit.get("created_at") or datetime.now(timezone.utc).isoformat()

        if not title or not url:
            continue

        raw_text = f"Points: {points} | Comments: {num_comments}"
        if story_text:
            raw_text = f"{raw_text} | {story_text[:500]}"

        signals.append(
            Signal(
                title=title,
                url=url,
                source="hackernews",
                raw_text=raw_text,
                published_at=published_at,
            )
        )

    return signals


if __name__ == "__main__":
    items = fetch_hackernews(min_points=100, lookback_hours=24, max_results=10)
    print(f"Fetched {len(items)} HN signals:\n")
    for s in items:
        print(f"- [{s.source}] {s.title}\n  {s.url}\n  {s.raw_text}\n")