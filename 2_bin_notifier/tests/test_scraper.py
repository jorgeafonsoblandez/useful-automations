from datetime import date

import pytest
import requests
import scraper


def page(*entries):
    """Fake page: escaped JSON blocks, as in the council's Next.js hydration script."""
    blocks = [
        rf'[\"$\",\"div\",null,{{\"icon\":\"{icon}\",\"x\":1,\"children\":\"{when}\"}}]' for icon, when in entries
    ]
    return "<script>self.__next_f.push([1,\"" + ",".join(blocks) + "\"])</script>"


def test_parses_all_three_collections():
    html = page(("rubbish", "Tuesday, 16 December"), ("food-waste", "Tuesday, 16 December"), ("recycle", "Tuesday, 23 December"))
    assert scraper.parse_collection_dates(html, today=date(2026, 12, 14)) == {
        "rubbish": date(2026, 12, 16),
        "food_scraps": date(2026, 12, 16),
        "recycling": date(2026, 12, 23),
    }


def test_january_date_seen_in_december_is_next_year():
    html = page(("rubbish", "Tuesday, 6 January"))
    assert scraper.parse_collection_dates(html, today=date(2026, 12, 30)) == {"rubbish": date(2027, 1, 6)}


def test_recent_past_date_stays_this_year():
    html = page(("recycle", "Tuesday, 9 December"))
    assert scraper.parse_collection_dates(html, today=date(2026, 12, 14)) == {"recycling": date(2026, 12, 9)}


def test_unknown_page_returns_nothing():
    assert scraper.parse_collection_dates("<html>redesigned</html>", today=date(2026, 12, 14)) == {}


def test_blocked_page_sends_fallback_link(monkeypatch):
    sent = []
    monkeypatch.setattr(scraper, "URL", "https://council.example/bins")
    monkeypatch.setattr(scraper, "fetch_page", lambda: (_ for _ in ()).throw(requests.HTTPError("406")))
    monkeypatch.setattr(scraper, "send_telegram", sent.append)
    scraper.main()
    assert len(sent) == 1 and "https://council.example/bins" in sent[0]


def test_missing_dates_send_alert_and_stop(monkeypatch):
    sent = []
    monkeypatch.setattr(scraper, "fetch_page", lambda: "<html></html>")
    monkeypatch.setattr(scraper, "send_telegram", sent.append)
    scraper.main()
    assert len(sent) == 1 and "couldn't find" in sent[0]


def test_send_telegram_needs_credentials(monkeypatch):
    monkeypatch.setattr(scraper, "TELEGRAM_TOKEN", None)
    with pytest.raises(SystemExit):
        scraper.send_telegram("hi")
