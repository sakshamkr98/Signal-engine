import re
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone

import feedparser
import httpx

from models import Signal

HTML_TAG_RE = re.compile(r"<[^>]+>")


def _clean_html(text: str) -> str:
    return " ".join(HTML_TAG_RE.sub(" ", text).split())


def _parse_date(entry) -> str:
    raw = entry.get("published") or entry.get("updated")
    if raw:
        try:
            return parsedate_to_datetime(raw).astimezone(timezone.utc).isoformat()
        except (TypeError, ValueError):
            pass
    return datetime.now(timezone.utc).isoformat()


def fetch_rss(feeds: list[dict], max_per_feed: int = 20) -> list[Signal]:
    signals: list[Signal] = []

    for feed_cfg in feeds:
        name = feed_cfg["name"]
        url = feed_cfg["url"]

        response = httpx.get(url, timeout=20, follow_redirects=True)
        response.raise_for_status()
        parsed = feedparser.parse(response.text)

        for entry in parsed.entries[:max_per_feed]:
            title = " ".join((entry.get("title") or "").split())
            link = (entry.get("link") or "").strip()
            summary = _clean_html(entry.get("summary") or entry.get("description") or "")

            if not title or not link:
                continue

            signals.append(
                Signal(
                    title=title,
                    url=link,
                    source=name,
                    raw_text=summary[:1000],
                    published_at=_parse_date(entry),
                )
            )

    return signals


if __name__ == "__main__":
    test_feeds = [{"name": "rss_cloudflare", "url": "https://blog.cloudflare.com/rss/"}]
    items = fetch_rss(test_feeds, max_per_feed=5)
    print(f"Fetched {len(items)} RSS signals:\n")
    for s in items:
        print(f"- [{s.source}] {s.title}\n  {s.url}\n  {s.raw_text[:160]}...\n")

