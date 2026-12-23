from datetime import datetime
from email.message import EmailMessage
from email.utils import formataddr
from html import escape
import os
import smtplib

from dotenv import load_dotenv

from models import Signal
from notifiers.base import BaseNotifier

load_dotenv(override=True)


def _format_source(source: str) -> str:
    labels = {
        "hackernews": "Hacker News",
        "huggingface": "Hugging Face",
        "openai_blog": "OpenAI News",
        "google_ai": "Google AI",
        "simon_willison": "Simon Willison",
        "latent_space": "Latent Space",
        "arxiv_cs.AI": "arXiv cs.AI",
    }
    return labels.get(source, source.replace("_", " ").title())


def _source_avatar(source: str) -> tuple[str, str]:
    """Returns (2-letter monogram, subtle background color) for the left avatar."""
    avatars = {
        "huggingface": ("HF", "#b45309"),
        "openai_blog": ("OA", "#0f766e"),
        "google_ai": ("GA", "#1d4ed8"),
        "simon_willison": ("SW", "#4d7c0f"),
        "latent_space": ("LS", "#6d28d9"),
        "hackernews": ("HN", "#c2410c"),
        "arxiv_cs.AI": ("AX", "#991b1b"),
    }
    if source in avatars:
        return avatars[source]
    initials = "".join(part[0] for part in source.split("_")[:2]).upper() or "AI"
    return (initials[:2], "#3f3f46")


def _format_category(category: str | None) -> str:
    labels = {
        "model_release": "Model Release",
        "ai_agents_tools": "Agents & Tools",
        "inference_systems": "Inference",
        "engineering_post": "Engineering",
        "noise": "Other",
    }
    if not category:
        return "Signal"
    return labels.get(category, category.replace("_", " ").title())


def _render_item_html(signal: Signal) -> str:
    score = signal.score or 0
    title = escape(signal.title)
    url = escape(signal.url, quote=True)
    source = escape(_format_source(signal.source))
    category = escape(_format_category(signal.category))
    initials, avatar_bg = _source_avatar(signal.source)

    body_parts = []
    if signal.one_line_takeaway:
        body_parts.append(escape(signal.one_line_takeaway))
    if signal.why_it_matters and score >= 9:
        body_parts.append(escape(signal.why_it_matters))
    snippet = " ".join(body_parts)

    meta_items = [f"{score}/10", category]
    if signal.has_code:
        meta_items.append("Has code")
    meta_line = " &middot; ".join(meta_items)

    return f"""
    <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="margin-bottom:20px;">
      <tr>
        <!-- Left circular source avatar -->
        <td valign="top" width="44" style="padding-top:2px;padding-right:12px;">
          <div style="width:36px;height:36px;border-radius:50%;background:{avatar_bg};color:#f4f4f5;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;font-size:12px;font-weight:700;line-height:36px;text-align:center;letter-spacing:0.02em;">
            {initials}
          </div>
        </td>

        <!-- Right bordered card -->
        <td valign="top" style="background:#141517;border:1px solid #2a2c30;border-radius:12px;padding:18px 20px;">
          <!-- Source name -->
          <div style="font-size:12px;font-weight:500;color:#9ca3af;margin-bottom:8px;">
            {source}
          </div>

          <!-- Bold title -->
          <div style="font-size:18px;font-weight:700;line-height:1.3;letter-spacing:-0.015em;margin-bottom:10px;">
            <a href="{url}" target="_blank" style="color:#f4f4f5;text-decoration:none;">
              {title}
            </a>
          </div>

          <!-- Snippet -->
          <div style="font-size:14px;line-height:1.6;color:#a1a1aa;margin-bottom:16px;">
            {snippet}
          </div>

          <!-- Outlined Read more button -->
          <div style="margin-bottom:14px;">
            <a href="{url}" target="_blank" style="display:inline-block;padding:7px 14px;border:1px solid #3f3f46;border-radius:8px;font-size:13px;font-weight:600;color:#e4e4e7;text-decoration:none;">
              Read more
            </a>
          </div>

          <!-- Quiet footer metadata -->
          <div style="font-size:12px;color:#71717a;">
            {meta_line}
          </div>
        </td>
      </tr>
    </table>
    """


def _build_html(signals: list[Signal], date_str: str) -> str:
    cards = "\n".join(_render_item_html(s) for s in signals)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="color-scheme" content="dark" />
  <title>Signal Brief</title>
</head>
<body style="margin:0;padding:0;background-color:#0e0f11;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Inter,Helvetica,Arial,sans-serif;color:#f4f4f5;">
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="background-color:#0e0f11;">
    <tr>
      <td align="center" style="padding:28px 16px 40px 16px;">
        <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="max-width:560px;">
          <!-- Minimal Header & Intro -->
          <tr>
            <td style="padding:0 2px 24px 2px;">
              <div style="font-size:20px;font-weight:700;letter-spacing:-0.02em;color:#f4f4f5;margin-bottom:8px;">
                Your Signal Brief <span style="color:#71717a;font-weight:500;">&middot; {escape(date_str)}</span>
              </div>
              <div style="font-size:14px;line-height:1.55;color:#a1a1aa;">
                Here are your briefs for today.
              </div>
            </td>
          </tr>

          <!-- Feed Cards -->
          <tr>
            <td>
              {cards}
            </td>
          </tr>

          <!-- Minimal Footer -->
          <tr>
            <td style="padding-top:12px;font-size:12px;color:#52525b;text-align:center;">
              Signal Engine V2 &middot; Run python rate.py to tune
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>
"""


def _build_plain_text(signals: list[Signal], date_str: str) -> str:
    lines = [
        f"Your Signal Brief ({date_str})",
        "Here are your briefs for today.",
        "",
    ]
    for i, s in enumerate(signals, start=1):
        code_tag = " · Has code" if s.has_code else ""
        lines.append(f"{i}. {_format_source(s.source)} — {s.title}")
        if s.one_line_takeaway:
            lines.append(f"   {s.one_line_takeaway}")
        lines.append(f"   Read more: {s.url}")
        lines.append(f"   {s.score}/10 · {_format_category(s.category)}{code_tag}")
        lines.append("")
    return "\n".join(lines)


class EmailNotifier(BaseNotifier):
    def __init__(self) -> None:
        self.sender = os.getenv("EMAIL_ADDRESS")
        self.password = os.getenv("EMAIL_APP_PASSWORD")
        self.recipient = os.getenv("EMAIL_TO", self.sender)

        if not self.sender or not self.password:
            raise ValueError("EMAIL_ADDRESS or EMAIL_APP_PASSWORD is missing in environment.")

    def send(self, signals: list[Signal], channel_label: str = "SIGNAL BRIEF") -> None:
        if not signals:
            return

        date_str = datetime.now().strftime("%b %d")
        top_title = signals[0].title
        if len(top_title) > 58:
            top_title = top_title[:55].rstrip() + "..."

        extra = len(signals) - 1
        subject = f"{top_title} and {extra} more" if extra > 0 else top_title

        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = formataddr(("Signal Brief", self.sender))
        msg["To"] = self.recipient

        msg.set_content(_build_plain_text(signals, date_str))
        msg.add_alternative(_build_html(signals, date_str), subtype="html")

        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
            smtp.login(self.sender, self.password)
            smtp.send_message(msg)

        print(f"   [EMAIL] Sent '{subject}' ({len(signals)} items) to {self.recipient}.")