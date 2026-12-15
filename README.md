# 🛠️ Useful Automations Monorepo

[![CI](https://github.com/jorgeafonsoblandez/useful-automations/actions/workflows/ci.yml/badge.svg)](https://github.com/jorgeafonsoblandez/useful-automations/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.12%20%7C%203.13-blue)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

A collection of robust, native Python automations to simplify daily tasks. Each tool is a standalone folder with its own `requirements.txt` and README, and runs either locally or free on GitHub Actions.

| Tool | What it does | Runs | Output |
| --- | --- | --- | --- |
| **[1. Account Auditor](./1_account_auditor)** | Scans your inbox read-only, groups the companies that hold your data and collects their real `List-Unsubscribe` links. Gemini can suggest account-deletion pages. | On demand (local or **Run workflow**) | `audit_report.html` |
| **[2. Bin Day Notifier](./2_bin_notifier)** | Reads your council's collection page and reminds you which bins go out, following public-holiday shifts. | Mondays 06:15 NZ time | Telegram message |
| **[3. Competitor Radar](./3_competitor_radar)** | Watches any number of URLs and alerts you to added and removed text (price drops, new products), ignoring lines that only moved. | Daily 08:00 UTC | Telegram diff alert |

## Sample outputs

Produced by each tool's own code with fictional data (no real inbox, address or site).

### 1. Account Auditor: `audit_report.html`

![Sample audit report: companies grouped by domain with email counts, last email date, real unsubscribe links tagged one-click, and AI-suggested delete links](docs/auditor-report.png)

Terminal summary from the same run:

```text
🏢 Top companies with your data (4 in total):
  - shop.example: 59 emails
  - music.example: 23 emails
  - airline.example: 15 emails
  - travelco.co.nz: 9 emails (no link)

🧠 Asking Gemini for account-deletion pages (domains only)...
✅ Saved audit_report.html. Open it in your browser.
```

`deals@mail.shop.example` and `orders@orders.shop.example` are merged into one company, `shop.example`.

### 2. Bin Day Notifier: Telegram message

When collection is the next day:

> 🗑️ Put out: Rubbish, Food Scraps, Recycling — collection is tomorrow (Tuesday 15 Dec).

When a public holiday moves it:

> 🗑️ Checked your bin day — next collection(s): Rubbish: Wednesday 16 Dec, Food Scraps: Wednesday 16 Dec, Recycling: Wednesday 23 Dec.

When the council site blocks the request:

> 🗑️ Couldn't check your bin day automatically today. Visit this link to see your next collection day: https://…

### 3. Competitor Radar: Telegram alert

A price drop and a new product on a watched page. Lines that only moved are not reported:

> 🚨 **Competitor Radar Alert** 🚨
>
> Changes detected on: [https://shop.example.com/deals](https://shop.example.com/deals)
>
> 🟢 **Added Content:**\
> • Summer Sale\
> • $99.00\
> • New: Smart Watch S2 - $249.00
>
> 🔴 **Removed Content:**\
> • Spring Sale\
> • $129.00
>
> *Go check the page to see the full details!*

## Design choices

- **Fail loudly, never silently.** Radar exits non-zero when a target cannot be fetched, so the Actions run turns red. Bin Notifier still sends a reminder with a direct link when the council site blocks it.
- **Secrets stay out of the repo.** Tokens, chat IDs and even address-specific URLs live in GitHub Actions secrets. State (snapshots, reports) is git-ignored.
- **Untrusted text is escaped.** Page text, URLs and AI output are HTML-escaped before they reach Telegram or the report.
- **Few dependencies.** The standard library first: `imaplib`, `difflib`, `email`, `zoneinfo`.

## Development

```bash
pip install -r requirements-dev.txt   # every tool's requirements plus pytest and ruff
ruff check .
pytest
```

The tests mock IMAP, HTTP and Telegram, so they need no credentials. CI runs lint and tests on Python 3.12 and 3.13 for every push.

## License

[MIT](LICENSE)
