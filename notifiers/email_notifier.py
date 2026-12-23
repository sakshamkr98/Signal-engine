import html
import os
import smtplib
from datetime import datetime
from email.message import EmailMessage

from dotenv import load_dotenv

from models import Signal
from notifiers.base import BaseNotifier

load_dotenv(override=True)


class EmailNotifier(BaseNotifier):
    def __init__(
        self,
        smtp_host: str = "smtp.gmail.com",
        smtp_port: int = 465,
    ) -> None:
        self.smtp_host = smtp_host
        self.smtp_port = smtp_port
        self.sender = os.getenv("EMAIL_ADDRESS")
        self.password = os.getenv("EMAIL_APP_PASSWORD")
        self.recipient = os.getenv("EMAIL_TO") or self.sender

        if not self.sender or not self.password or not self.recipient:
            raise ValueError(
                "Missing EMAIL_ADDRESS, EMAIL_APP_PASSWORD, or EMAIL_TO in environment."
            )

    def _build_subject(self, signals: list[Signal]) -> str:
        date_str = datetime.now().strftime("%b %d")
        top_title = signals[0].title.strip()
        if len(top_title) > 55:
            top_title = top_title[:52].rstrip() + "..."
        return f"Signal Brief ({date_str}) — {top_title}"

    

    def _format_source(self, source: str) -> str:
        mapping = {
            "hackernews": "Hacker News",
            "huggingface": "Hugging Face",
            "openai_blog": "OpenAI News",
            "google_ai": "Google AI",
            "simon_willison": "Simon Willison",
            "latent_space": "Latent Space",
            "arxiv_cs.AI": "arXiv cs.AI",
        }
        return mapping.get(source, source.replace("_", " ").title())

    def _build_plain_text(self, signals: list[Signal], date_str: str) -> str:
        lines = [
            f"SIGNAL BRIEF — {date_str}",
            f"{len(signals)} curated item(s)",
            "-" * 56,
            "",
        ]
        for i, s in enumerate(signals, start=1):
            source_label = self._format_source(s.source)
            code_note = " | Code Available" if s.has_code else ""
            lines.append(f"{i}. {s.title}")
            lines.append(f"   Score: {s.score}/10 | {source_label}{code_note}")
            lines.append(f"   {s.url}")
            if s.one_line_takeaway:
                lines.append(f"   Summary: {s.one_line_takeaway}")
            if s.why_it_matters:
                lines.append(f"   Relevance: {s.why_it_matters}")
            lines.append("")
        return "\n".join(lines)

    def _render_item_html(self, s: Signal) -> str:
        score = s.score or 0
        source_label = html.escape(self._format_source(s.source))
        category = html.escape((s.category or "general").replace("_", " ").upper())
        code_tag = (
            ' &middot; <span style="color:#047857;font-weight:600;">CODE</span>'
            if s.has_code
            else ""
        )
        accent = "#047857" if score >= 9 else "#1d4ed8"
        takeaway = html.escape(s.one_line_takeaway or s.raw_text[:200])
        why = html.escape(s.why_it_matters or "")

        why_html = (
            f'<p style="margin:6px 0 0;font-size:13px;line-height:1.5;color:#52525b;">'
            f'<span style="color:#18181b;font-weight:600;">Why it matters:</span> {why}</p>'
            if why
            else ""
        )

        return f"""
        <tr>
          <td style="padding:18px 0;border-bottom:1px solid #e4e4e7;">
            <p style="margin:0 0 6px;font-size:11px;letter-spacing:0.04em;text-transform:uppercase;color:#71717a;">
              <span style="color:{accent};font-weight:700;">{score}/10</span>
              &nbsp;&middot;&nbsp;{category}
              &nbsp;&middot;&nbsp;{source_label}{code_tag}
            </p>
            <a href="{html.escape(s.url)}" style="display:inline-block;margin:0;font-size:16px;line-height:1.35;font-weight:600;color:#09090b;text-decoration:none;">
              {html.escape(s.title)}
            </a>
            <p style="margin:6px 0 0;font-size:14px;line-height:1.55;color:#27272a;">
              {takeaway}
            </p>
            {why_html}
          </td>
        </tr>
        """

    def _build_html(self, signals: list[Signal], date_str: str) -> str:
        priority = [s for s in signals if (s.score or 0) >= 9]
        digest = [s for s in signals if (s.score or 0) < 9]

        sections = []
        if priority:
            rows = "".join(self._render_item_html(s) for s in priority)
            sections.append(
                f"""
                <tr>
                  <td style="padding:16px 0 4px;">
                    <p style="margin:0;font-size:11px;font-weight:700;letter-spacing:0.08em;text-transform:uppercase;color:#047857;">
                      High Priority &middot; Score 9–10
                    </p>
                  </td>
                </tr>
                {rows}
                """
            )

        if digest:
            rows = "".join(self._render_item_html(s) for s in digest)
            sections.append(
                f"""
                <tr>
                  <td style="padding:24px 0 4px;">
                    <p style="margin:0;font-size:11px;font-weight:700;letter-spacing:0.08em;text-transform:uppercase;color:#1d4ed8;">
                      Daily Digest &middot; Score 7–8
                    </p>
                  </td>
                </tr>
                {rows}
                """
            )

        return f"""
        <!DOCTYPE html>
        <html lang="en">
          <body style="margin:0;padding:0;background:#f4f4f5;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:#18181b;">
            <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:#f4f4f5;padding:32px 16px;">
              <tr>
                <td align="center">
                  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:620px;background:#ffffff;border:1px solid #e4e4e7;border-radius:8px;padding:32px;">
                    <tr>
                      <td style="padding-bottom:16px;border-bottom:2px solid #09090b;">
                        <p style="margin:0;font-size:11px;font-weight:600;letter-spacing:0.1em;text-transform:uppercase;color:#71717a;">
                          {html.escape(date_str)}
                        </p>
                        <h1 style="margin:4px 0 0;font-size:22px;font-weight:700;letter-spacing:-0.02em;color:#09090b;">
                          Signal Brief
                        </h1>
                      </td>
                    </tr>
                    {''.join(sections)}
                    <tr>
                      <td style="padding-top:20px;font-size:12px;color:#71717a;line-height:1.5;">
                        {len(signals)} item(s) curated by your Personal Signal Engine &middot;
                        Scored with Gemini 3.5 Flash-Lite &middot; Stored in Supabase
                      </td>
                    </tr>
                  </table>
                </td>
              </tr>
            </table>
          </body>
        </html>
        """

    def send(self, signals: list[Signal], channel_label: str = "SIGNALS") -> None:
        if not signals:
            return

        date_str = datetime.now().strftime("%A, %B %d, %Y")
        msg = EmailMessage()
        msg["Subject"] = self._build_subject(signals)
        msg["From"] = f"Signal Brief <{self.sender}>"
        msg["To"] = self.recipient

        msg.set_content(self._build_plain_text(signals, date_str))
        msg.add_alternative(self._build_html(signals, date_str), subtype="html")

        with smtplib.SMTP_SSL(self.smtp_host, self.smtp_port) as server:
            server.login(self.sender, self.password)
            server.send_message(msg)

        print(f"   [EMAIL] Sent '{msg['Subject']}' ({len(signals)} items) to {self.recipient}.")