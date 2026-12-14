"""Account & Subscription Auditor.

Connects to your inbox over IMAP (read-only), finds the companies that send you
automated email, and writes ``audit_report.html`` with:

- the real unsubscribe link each company puts in its ``List-Unsubscribe``
  header (RFC 2369 / RFC 8058), so the links are never guessed;
- optionally, an AI-suggested "delete my account" page per company. Only the
  company domains are sent to Gemini, never your email content.
"""

from __future__ import annotations

import email
import html
import imaplib
import os
import re
from dataclasses import dataclass, field
from datetime import datetime
from email.utils import parseaddr, parsedate_to_datetime

from dotenv import load_dotenv
from pydantic import BaseModel

load_dotenv()

DEFAULT_MODEL = "gemini-3.6-flash"
SCAN_LIMIT = 3000  # most recent matching emails to read
CHUNK_SIZE = 200  # emails per IMAP FETCH round-trip
TOP_COMPANIES = 30
REPORT_FILE = "audit_report.html"
# BODY.PEEK reads headers without marking the emails as read.
FETCH_QUERY = "(BODY.PEEK[HEADER.FIELDS (FROM DATE LIST-UNSUBSCRIBE LIST-UNSUBSCRIBE-POST)])"

# Second-level labels used under country TLDs: mail.example.co.nz -> example.co.nz
SECOND_LEVEL = {"co", "com", "org", "net", "gov", "ac", "edu", "govt", "ltd"}


@dataclass
class Company:
    domain: str
    emails: int = 0
    senders: set[str] = field(default_factory=set)
    last_seen: datetime | None = None
    unsubscribe_url: str | None = None
    unsubscribe_mailto: str | None = None
    one_click: bool = False
    delete_url: str | None = None


# ---------------------------------------------------------------- parsing

def company_domain(address: str) -> str:
    """Collapse sender subdomains into one company: news.shop.co.nz -> shop.co.nz."""
    domain = address.rsplit("@", 1)[-1].strip().lower().rstrip(".>")
    labels = domain.split(".")
    if len(labels) >= 3 and len(labels[-1]) == 2 and labels[-2] in SECOND_LEVEL:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:])


def parse_list_unsubscribe(value: str | None) -> tuple[str | None, str | None]:
    """Return (https_url, mailto) from a List-Unsubscribe header."""
    if not value:
        return None, None
    url = mailto = None
    for target in re.findall(r"<([^>]+)>", re.sub(r"\s+", "", value)):
        if target.lower().startswith("https://") and not url:
            url = target
        elif target.lower().startswith("mailto:") and not mailto:
            mailto = target
    return url, mailto


def parse_date(value: str | None) -> datetime | None:
    try:
        parsed = parsedate_to_datetime(value) if value else None
    except (TypeError, ValueError):
        return None
    return parsed.replace(tzinfo=None) if parsed else None


def add_message(companies: dict[str, Company], raw_headers: bytes) -> None:
    """Fold one email's headers into the per-company totals."""
    msg = email.message_from_bytes(raw_headers)
    address = parseaddr(msg.get("From", ""))[1].lower()
    if "@" not in address:
        return
    domain = company_domain(address)
    company = companies.setdefault(domain, Company(domain))
    company.emails += 1
    company.senders.add(address)

    sent = parse_date(msg.get("Date"))
    newest = sent and (company.last_seen is None or sent > company.last_seen)
    if newest:
        company.last_seen = sent

    url, mailto = parse_list_unsubscribe(msg.get("List-Unsubscribe"))
    one_click = "one-click" in (msg.get("List-Unsubscribe-Post") or "").lower()
    # Keep the link from the newest email: old links tend to expire.
    if url and (newest or not company.unsubscribe_url):
        company.unsubscribe_url, company.one_click = url, one_click
    if mailto and (newest or not company.unsubscribe_mailto):
        company.unsubscribe_mailto = mailto


# ---------------------------------------------------------------- IMAP

def scan_inbox(server: str, account: str, password: str, limit: int = SCAN_LIMIT) -> tuple[dict[str, Company], int]:
    print(f"🔒 Connecting to {server}...")
    mail = imaplib.IMAP4_SSL(server)
    mail.login(account, password)
    try:
        mail.select("INBOX", readonly=True)
        print("🔍 Searching for automated email (anything with an unsubscribe option)...")
        status, data = mail.search(None, 'BODY "unsubscribe"')
        if status != "OK":
            return {}, 0
        ids = data[0].split()[-limit:]
        print(f"📥 Reading headers of the {len(ids)} most recent matches...")

        companies: dict[str, Company] = {}
        for i in range(0, len(ids), CHUNK_SIZE):
            status, parts = mail.fetch(b",".join(ids[i : i + CHUNK_SIZE]), FETCH_QUERY)
            if status != "OK":
                continue
            for part in parts:
                if isinstance(part, tuple):
                    add_message(companies, part[1])
        return companies, len(ids)
    finally:
        mail.logout()


# ---------------------------------------------------------------- AI (optional)

class DeleteLink(BaseModel):
    domain: str
    delete_url: str


def suggest_delete_links(domains: list[str], api_key: str, model: str) -> dict[str, str]:
    """Ask Gemini for each company's account-deletion page. Only domains are sent."""
    from google import genai
    from google.genai import types

    prompt = (
        "For each company domain below, give the official web page where a user can delete "
        "their account or request deletion of their personal data. Use the company's own site. "
        "If you do not know a page, use the company's privacy policy URL. Return https URLs only.\n\n"
        + "\n".join(f"- {d}" for d in domains)
    )
    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=model,
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=0.2,
            response_mime_type="application/json",
            response_schema=list[DeleteLink],
        ),
    )
    links = response.parsed or []
    return {link.domain.lower(): link.delete_url for link in links if link.delete_url.startswith("https://")}


# ---------------------------------------------------------------- report

def _link(url: str | None, label: str) -> str:
    if not url or not url.lower().startswith(("https://", "http://", "mailto:")):
        return ""
    return f'<a href="{html.escape(url)}" target="_blank" rel="noopener noreferrer">{label}</a>'


def render_report(companies: list[Company], scanned: int, generated: datetime | None = None) -> str:
    generated = generated or datetime.now()
    rows = []
    for c in companies:
        unsubscribe = _link(c.unsubscribe_url, "Unsubscribe") or _link(c.unsubscribe_mailto, "Email to unsubscribe")
        if c.one_click and c.unsubscribe_url:
            unsubscribe += ' <span class="tag">one-click</span>'
        last = f"{c.last_seen:%d %b %Y}" if c.last_seen else ""
        rows.append(
            "<tr>"
            f"<td><b>{html.escape(c.domain)}</b><br><small>{len(c.senders)} sender(s)</small></td>"
            f'<td class="num">{c.emails}</td>'
            f"<td>{last}</td>"
            f"<td>{unsubscribe or '<small>none in headers</small>'}</td>"
            f"<td>{_link(c.delete_url, 'Delete account')}</td>"
            "</tr>"
        )
    with_links = sum(1 for c in companies if c.unsubscribe_url or c.unsubscribe_mailto)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Account audit</title>
<style>
  body {{ font: 15px/1.5 system-ui, sans-serif; max-width: 1000px; margin: 2rem auto; padding: 0 1rem;
         color: #1d1d1f; background: #fafafa; }}
  h1 {{ margin-bottom: .2rem; }}
  .note {{ color: #555; font-style: italic; }}
  table {{ width: 100%; border-collapse: collapse; background: #fff; }}
  th, td {{ padding: .6rem .8rem; border-bottom: 1px solid #e5e5e5; text-align: left; vertical-align: top; }}
  th {{ background: #f0f0f0; }}
  .num {{ text-align: right; }}
  .tag {{ font-size: .75rem; background: #e3f5e1; color: #1d6b19; padding: 0 .4rem; border-radius: 4px; }}
  small {{ color: #777; }}
  a {{ color: #0b57d0; }}
</style>
</head>
<body>
<h1>Account &amp; subscription audit</h1>
<p class="note">Based on the {scanned} most recent emails with an unsubscribe option, generated {generated:%d %b %Y %H:%M}.
{with_links} of {len(companies)} companies list a real unsubscribe link in their email headers.
"Delete account" links are AI suggestions: check them before you use them.</p>
<table>
<thead><tr><th>Company</th><th class="num">Emails</th><th>Last email</th><th>Unsubscribe</th><th>Delete account</th></tr></thead>
<tbody>
{chr(10).join(rows)}
</tbody>
</table>
</body>
</html>
"""


# ---------------------------------------------------------------- main

def main() -> int:
    account, password = os.getenv("EMAIL_ACCOUNT"), os.getenv("APP_PASSWORD")
    if not account or not password:
        print("❌ Set EMAIL_ACCOUNT and APP_PASSWORD in your .env file.")
        return 1
    try:
        companies, scanned = scan_inbox(os.getenv("IMAP_SERVER", "imap.gmail.com"), account, password)
    except imaplib.IMAP4.error as e:
        print(f"❌ Login failed: {e}\nUse an App Password, not your main account password.")
        return 1
    if not companies:
        print("No automated email found.")
        return 0

    top = sorted(companies.values(), key=lambda c: c.emails, reverse=True)[:TOP_COMPANIES]
    print(f"\n🏢 Top companies with your data ({len(companies)} in total):")
    for c in top:
        print(f"  - {c.domain}: {c.emails} emails{'' if c.unsubscribe_url or c.unsubscribe_mailto else ' (no link)'}")

    api_key = os.getenv("GEMINI_API_KEY")
    if api_key:
        print("\n🧠 Asking Gemini for account-deletion pages (domains only)...")
        try:
            links = suggest_delete_links([c.domain for c in top], api_key, os.getenv("GEMINI_MODEL") or DEFAULT_MODEL)
            for c in top:
                c.delete_url = links.get(c.domain)
        except Exception as e:  # the report is still useful without AI
            print(f"⚠️ Gemini failed, writing the report without delete links: {e}")
    else:
        print("\nℹ️ No GEMINI_API_KEY: the report will have unsubscribe links only.")

    with open(REPORT_FILE, "w", encoding="utf-8") as f:
        f.write(render_report(top, scanned))
    print(f"✅ Saved {REPORT_FILE}. Open it in your browser.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
