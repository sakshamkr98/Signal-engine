import yaml

from collectors.arxiv import fetch_arxiv
from collectors.hackernews import fetch_hackernews
from collectors.rss import fetch_rss
from db.supabase_client import get_client, get_recent_feedback, get_seen_urls, upsert_signals
from engine.filter import filter_signals
from engine.scorer import score_signals
from models import Signal
from notifiers.base import BaseNotifier
from notifiers.console import ConsoleNotifier
from notifiers.email_notifier import EmailNotifier


def load_config(path: str = "config.yaml") -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def build_notifiers(active_names: list[str]) -> list[BaseNotifier]:
    registry: dict[str, type[BaseNotifier]] = {
        "console": ConsoleNotifier,
        # Later milestones will register:
        # "telegram": TelegramNotifier,
        # "discord": DiscordNotifier,
        "email": EmailNotifier,
    }
    notifiers: list[BaseNotifier] = []
    for name in active_names:
        cls = registry.get(name)
        if not cls:
            raise ValueError(f"Unknown notifier '{name}'. Available: {list(registry.keys())}")
        notifiers.append(cls())
    return notifiers


def collect_all(config: dict) -> list[Signal]:
    sources = config.get("sources", {})
    raw_signals: list[Signal] = []

    hn_cfg = sources.get("hackernews", {})
    if hn_cfg.get("enabled"):
        raw_signals.extend(
            fetch_hackernews(
                min_points=hn_cfg.get("min_points", 100),
                lookback_hours=hn_cfg.get("lookback_hours", 24),
                max_results=hn_cfg.get("max_items", 40),
            )
        )

    # Support both old `sources.rss.feeds` and new `sources.rss_feeds`
    rss_feeds = sources.get("rss_feeds") or sources.get("rss", {}).get("feeds", [])
    enabled_rss = [f for f in rss_feeds if f.get("enabled", True)]
    if enabled_rss:
        raw_signals.extend(fetch_rss(enabled_rss))

    arxiv_cfg = sources.get("arxiv", {})
    if arxiv_cfg.get("enabled"):
        raw_signals.extend(fetch_arxiv(arxiv_cfg.get("feeds", [])))

    return raw_signals


def main() -> None:
    config = load_config()
    thresholds = config.get("thresholds", {})
    instant_t = thresholds.get("instant", 9)
    digest_t = thresholds.get("digest", 7)

    # Connect to Supabase & load already-seen URLs
    db_client = get_client()
    seen_urls = get_seen_urls(db_client, days=14)
    print(f"0. Connected to Supabase ({len(seen_urls)} seen URLs in last 14 days).")

    print("1. Collecting raw signals...")
    raw_signals = collect_all(config)
    print(f"   Collected {len(raw_signals)} raw signals.")

    print("2. Running Stage 1 deterministic filter...")
    filtering_cfg = config.get("filtering", {})
    survivors = filter_signals(
        signals=raw_signals,
        blocklist=filtering_cfg.get("blocklist", []),
        allowlist=filtering_cfg.get("allowlist", {}),
        trusted_sources=filtering_cfg.get("trusted_sources", []),
        seen_urls=seen_urls,
        build_proof=filtering_cfg.get("build_proof", []),
        per_source_cap=filtering_cfg.get("per_source_cap", {}),
    )
    print(f"   {len(survivors)} / {len(raw_signals)} survived Stage 1.")

    feedback_examples = get_recent_feedback(db_client, limit_per_vote=5)
    print(
        f"   Loaded feedback calibration "
        f"({len(feedback_examples['useful'])} useful, {len(feedback_examples['noise'])} noise)."
    )

    print("3. Running Stage 2 Gemini Flash scoring...")
    scoring_cfg = config.get("scoring", {})
    scored = score_signals(
        signals=survivors,
        model=scoring_cfg.get("model", "gemini-3.5-flash-lite"),
        max_items=scoring_cfg.get("max_items_per_run", 14),
        sleep_seconds=scoring_cfg.get("sleep_seconds", 4.0),
        feedback_examples=feedback_examples,
    )

    saved_count = upsert_signals(
        db_client,
        scored,
        instant_threshold=instant_t,
        digest_threshold=digest_t,
    )
    print(f"   Saved {saved_count} scored items to Supabase.")

    instant = [s for s in scored if (s.score or 0) >= instant_t]
    digest = [s for s in scored if digest_t <= (s.score or 0) < instant_t]
    dropped = len(scored) - len(instant) - len(digest)
    print(f"   Scored {len(scored)} items -> Instant: {len(instant)} | Digest: {len(digest)} | Dropped: {dropped}")

    print("4. Dispatching to active notifiers...")
    deliverables = instant + digest  # Already sorted highest score first
    if deliverables:
        active_names = config.get("notifiers", {}).get("active", ["console"])
        notifiers = build_notifiers(active_names)
        label = (
            f"SIGNAL BRIEF ({len(instant)} instant, {len(digest)} digest)"
            if instant
            else f"DAILY DIGEST ({len(digest)} items)"
        )
        for notifier in notifiers:
            notifier.send(deliverables, channel_label=label)
    else:
        print("   No items met the digest threshold today. Skipping email.")


if __name__ == "__main__":
    main()