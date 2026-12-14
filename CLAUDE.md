# Useful Automations

Monorepo of three standalone Python automations. Each folder has its own `README.md`, `requirements.txt` and `.env` (git-ignored; `.env.example` lists the variable names).

- `1_account_auditor/`: scans a local IMAP inbox to find which companies hold your data (`scanner.py`). Writes `audit_report.md` / `.html`.
- `2_bin_notifier/`: scrapes the local council website and sends a Telegram reminder (`scraper.py`).
- `3_competitor_radar/`: watches a URL for changes and sends Telegram diff alerts (`radar.py`). Stores `snapshot_*.txt`.

## Rules
- Never read, print or commit `.env` files. Use `.env.example` for variable names.
- `audit_report.*` and `snapshot_*.txt` can contain personal data. Don't open them unless I ask.
- Each tool is independent: install and run per folder (`pip install -r requirements.txt`, then run the script).
- Keep them dependency-light: prefer the standard library over new packages.
- Tests live in each tool's `tests/` folder. Run `ruff check .` and `pytest` from the repo root (settings in `pyproject.toml`, tools in `requirements-dev.txt`).

## graphify
A knowledge graph may exist in `graphify-out/`. This repo is small, so grep is usually enough. Run `graphify update .` after big changes only if the graph is being used.

<!-- efficiency:start -->
## Working rules (token efficiency)
- Search first, then read only the needed line ranges.
- Make targeted edits. Never rewrite a file to change a few lines.
- No recap of diffs and no restating my request: say what changed and what's next.
- Unclear approach or multi-file change: give a 3-line plan and wait for my OK.
- Tell me to /clear when the task changes and /compact when context gets heavy.
<!-- efficiency:end -->
