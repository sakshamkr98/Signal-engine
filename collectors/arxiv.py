import re
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import feedparser
import httpx

from models import Signal

HTML_TAG_RE = re.compile(r"<[^>]+>")
HEADERS = {
    "User-Agent": "signal-engine/0.1 (personal research aggregator; +https://github.com/sakshamkr98)"
}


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


def fetch_arxiv(feeds: list[dict], max_per_feed: int = 30) -> list[Signal]:
    signals: list[Signal] = []

    for i, feed_cfg in enumerate(feeds):
        name = feed_cfg["name"]
        url = feed_cfg["url"]

        if i > 0:
            time.sleep(1.5)

        try:
            response = httpx.get(url, headers=HEADERS, timeout=20, follow_redirects=True)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            print(f"   [WARN] Skipping {name} ({url}): {exc}")
            continue

        parsed = feedparser.parse(response.text)

        for entry in parsed.entries[:max_per_feed]:
            title = " ".join((entry.get("title") or "").split())
            link = (entry.get("link") or "").strip()
            summary = _clean_html(entry.get("summary") or "")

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
    test_feeds = [{"name": "arxiv_cs.CR", "url": "https://export.arxiv.org/rss/cs.CR"}]
    items = fetch_arxiv(test_feeds, max_per_feed=5)
    print(f"Fetched {len(items)} arXiv signals:\n")
    for s in items:
        print(f"- [{s.source}] {s.title}\n  {s.url}\n  {s.raw_text[:160]}...\n")