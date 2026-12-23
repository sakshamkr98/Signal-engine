import re
from collections import defaultdict
from urllib.parse import urlparse, urlunparse

from models import Signal


def _normalize_url(url: str) -> str:
    parsed = urlparse(url.strip())
    return urlunparse((parsed.scheme.lower(), parsed.netloc.lower(), parsed.path.rstrip("/"), "", "", ""))


def _matches_term(text: str, term: str) -> bool:
    escaped = re.escape(term.strip().lower())
    return re.search(rf"\b{escaped}\b", text) is not None


def filter_signals(
    signals: list[Signal],
    seen_urls: set[str],
    allowlist: dict[str, list[str]],
    blocklist: list[str],
    build_proof: list[str] | None = None,
    per_source_cap: dict[str, int] | None = None,
    trusted_sources: list[str] | None = None,
) -> list[Signal]:
    build_proof = build_proof or []
    per_source_cap = per_source_cap or {}
    trusted = set(trusted_sources or [])

    local_seen = {_normalize_url(u) for u in seen_urls}
    # Bucket survivors by source along with a priority score
    buckets: dict[str, list[tuple[int, Signal]]] = defaultdict(list)

    for signal in signals:
        norm_url = _normalize_url(signal.url)
        if not norm_url or norm_url in local_seen:
            continue
        local_seen.add(norm_url)

        haystack = f"{signal.title} {signal.raw_text}".lower()

        # 1. Hard blocklist exclusion (applies to ALL sources, including trusted)
        if any(_matches_term(haystack, term) for term in blocklist):
            continue

        # 2. Trusted sources bypass allowlist; noisy sources must match at least one AI topic
        matched_tags: list[str] = []
        for group_name, terms in allowlist.items():
            if any(_matches_term(haystack, term) for term in terms):
                matched_tags.append(group_name)

        if not matched_tags:
            if signal.source in trusted:
                matched_tags.append("trusted_source")
            else:
                continue

        # 3. Optional proof-of-work boost (adds priority, does NOT pass off-topic items)
        has_proof = any(_matches_term(f"{haystack} {norm_url}", term) for term in build_proof)
        if has_proof:
            matched_tags.append("build_proof")

        signal.matched_tags = matched_tags
        priority = len(matched_tags) + (1 if has_proof else 0)
        buckets[signal.source].append((priority, signal))

    # 4. Sort inside each source by priority (highest tag density + build proof first) and apply per-source cap
    capped_buckets: dict[str, list[Signal]] = {}
    default_cap = per_source_cap.get("default", 2)

    for source, items in buckets.items():
        items.sort(key=lambda pair: pair[0], reverse=True)
        cap = per_source_cap.get(source, default_cap)
        capped_buckets[source] = [sig for _, sig in items[:cap]]

    # 5. Round-robin interleave across sources so no single feed dominates signals[:max_items]
    interleaved: list[Signal] = []
    source_names = list(capped_buckets.keys())
    max_len = max((len(v) for v in capped_buckets.values()), default=0)

    for idx in range(max_len):
        for source in source_names:
            if idx < len(capped_buckets[source]):
                interleaved.append(capped_buckets[source][idx])

    return interleaved