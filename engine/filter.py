from models import Signal


def _normalize_url(url: str) -> str:
    return url.strip().rstrip("/").lower()


def filter_signals(
    signals: list[Signal],
    blocklist: list[str],
    allowlist: dict[str, list[str]],
    seen_urls: set[str] | None = None,
) -> list[Signal]:
    seen = {_normalize_url(u) for u in (seen_urls or set())}
    block_terms = [t.lower() for t in blocklist]
    allow_groups = {
        group: [t.lower() for t in terms]
        for group, terms in allowlist.items()
    }

    survivors: list[Signal] = []

    for signal in signals:
        norm_url = _normalize_url(signal.url)

        # 1. Deduplicate against DB / current run
        if norm_url in seen:
            continue
        seen.add(norm_url)

        haystack = f"{signal.title} {signal.raw_text} {signal.url}".lower()

        # 2. Hard negative blocklist
        if any(term in haystack for term in block_terms):
            continue

        # 3. Positive keyword allowlist (must match at least one group)
        matched_tags: list[str] = []
        for group, terms in allow_groups.items():
            if any(term in haystack for term in terms):
                matched_tags.append(group)

        if not matched_tags:
            continue

        signal.matched_tags = matched_tags
        survivors.append(signal)

    return survivors