import difflib
import hashlib
import html
import os
import sys

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv

load_dotenv()

# Configuration
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
TARGET_URLS = os.getenv("TARGET_URLS", os.getenv("TARGET_URL")) # Backwards compatible
MAX_LINES = 5  # changed lines per section in an alert
MAX_LINE_LENGTH = 80  # characters kept from each changed line

def shorten(line: str, limit: int = MAX_LINE_LENGTH) -> str:
    """Trim a line for the alert; add an ellipsis only when something was cut."""
    return line if len(line) <= limit else line[: limit - 1].rstrip() + "…"

def changed_lines(previous_text: str, current_text: str) -> tuple[list[str], list[str]]:
    """Lines added and removed between two snapshots, ignoring lines that only moved."""
    diff = difflib.unified_diff(previous_text.splitlines(), current_text.splitlines(), lineterm="", n=0)
    diff_lines = [line for line in list(diff)[2:] if not line.startswith("@@")]  # skip file headers
    raw_added = [line[1:].strip() for line in diff_lines if line.startswith("+") and line[1:].strip()]
    raw_removed = [line[1:].strip() for line in diff_lines if line.startswith("-") and line[1:].strip()]
    added_set, removed_set = set(raw_added), set(raw_removed)
    added = [line for line in raw_added if line not in removed_set]
    removed = [line for line in raw_removed if line not in added_set]
    return added, removed

def build_alert(url: str, added: list[str], removed: list[str]) -> str:
    """Telegram HTML alert. Page text and URL are escaped so they cannot break the markup."""
    safe_url = html.escape(url, quote=True)
    message = f"🚨 <b>Competitor Radar Alert</b> 🚨\n\nChanges detected on: <a href=\"{safe_url}\">{safe_url}</a>\n"
    for title, lines in (("🟢 <b>Added Content:</b>", added), ("🔴 <b>Removed Content:</b>", removed)):
        if lines:
            message += f"\n{title}\n"
            for line in lines[:MAX_LINES]:
                message += f"• {html.escape(shorten(line))}\n"
            if len(lines) > MAX_LINES:
                message += f"<i>…and {len(lines) - MAX_LINES} more</i>\n"
    message += "\n<i>Go check the page to see the full details!</i>"
    return message

def get_snapshot_filename(url: str) -> str:
    """Generates a safe, unique filename for each URL's snapshot."""
    url_hash = hashlib.md5(url.encode('utf-8')).hexdigest()
    return f"snapshot_{url_hash}.txt"

def send_telegram_message(message: str) -> bool:
    """Sends a message via Telegram."""
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        print("Telegram credentials missing. Printing to console instead:")
        print(message)
        return True

    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": message,
        "parse_mode": "HTML"
    }
    response = requests.post(url, json=payload, timeout=15)
    if response.status_code != 200:
        print(f"Failed to send Telegram message: {response.text}")
        return False
    print("✅ Alert sent to Telegram!")
    return True

def fetch_page_text(url: str) -> str:
    """Uses requests and BeautifulSoup to extract visible text."""
    print(f"🔍 Scraping {url}...")
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }

    response = requests.get(url, headers=headers, timeout=15)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    for script in soup(["script", "style", "noscript", "meta", "header", "footer"]):
        script.decompose()

    text = soup.get_text(separator="\n")
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return "\n".join(lines)

def process_url(url: str) -> bool:
    """Check one URL. Returns False if the page could not be fetched or the alert failed."""
    try:
        current_text = fetch_page_text(url)
    except Exception as e:
        print(f"❌ Failed to process {url}: {e}")
        return False

    state_file = get_snapshot_filename(url)

    # Check if we have a previous snapshot to compare against
    if not os.path.exists(state_file):
        print(f"📝 No previous snapshot found for {url}. Saving initial state...")
        with open(state_file, "w", encoding="utf-8") as f:
            f.write(current_text)
        print("✅ Initial state saved!")
        return True

    # Read the old snapshot
    with open(state_file, encoding="utf-8") as f:
        previous_text = f.read()

    if current_text == previous_text:
        print(f"💤 No changes detected on {url}.")
        return True

    # If it differs, let's find out what changed!
    print(f"🚨 Changes detected on {url}! Generating report...")

    added, removed = changed_lines(previous_text, current_text)

    # If after filtering there are no actual text changes, skip the alert!
    if not added and not removed:
        print(f"💤 Only layout/movement changes detected on {url}. Skipping alert.")
        # We still save the state below so we have the latest HTML structure
    elif not send_telegram_message(build_alert(url, added, removed)):
        # Keep the old snapshot so the same change is alerted again next run
        return False

    # Save the new state so we don't alert again tomorrow unless it changes again
    with open(state_file, "w", encoding="utf-8") as f:
        f.write(current_text)
    print(f"✅ State updated for {url}.")
    return True

def main():
    if not TARGET_URLS:
        print("❌ Please set TARGET_URLS in your .env file (comma-separated if multiple).")
        sys.exit(1)

    urls = [u.strip() for u in TARGET_URLS.split(",") if u.strip()]
    print(f"🚀 Starting Radar for {len(urls)} target(s)...")

    failed = []
    for url in urls:
        if not process_url(url):
            failed.append(url)
        print("-" * 30)

    if failed:
        # Exit non-zero so the GitHub Actions run shows red instead of failing silently
        print(f"❌ {len(failed)} of {len(urls)} target(s) failed.")
        sys.exit(1)

if __name__ == "__main__":
    main()
