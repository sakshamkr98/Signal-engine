from models import Signal
from notifiers.base import BaseNotifier


class ConsoleNotifier(BaseNotifier):
    def send(self, signals: list[Signal], channel_label: str = "SIGNALS") -> None:
        print(f"\n{'=' * 70}")
        print(f"  {channel_label} ({len(signals)} items)")
        print(f"{'=' * 70}")

        if not signals:
            print("  No signals matched the current filters.")
            print(f"{'=' * 70}\n")
            return

        for idx, s in enumerate(signals, start=1):
            tags = ", ".join(s.matched_tags) if s.matched_tags else "none"
            score_str = f" | Score: {s.score}/10" if s.score is not None else ""
            print(f"\n{idx}. [{s.source}]{score_str} | Tags: {tags}")
            print(f"   {s.title}")
            print(f"   {s.url}")
            if s.one_line_takeaway:
                print(f"   Takeaway: {s.one_line_takeaway}")
            else:
                preview = s.raw_text[:180].replace("\n", " ")
                print(f"   Preview: {preview}")

        print(f"\n{'=' * 70}\n")