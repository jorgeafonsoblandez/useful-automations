from unittest.mock import MagicMock

import pytest
import radar


@pytest.fixture(autouse=True)
def no_network(monkeypatch, tmp_path):
    """Never send real alerts: drop any credentials a local .env loaded, and work in a temp folder."""
    monkeypatch.setattr(radar, "TELEGRAM_BOT_TOKEN", None)
    monkeypatch.setattr(radar, "TELEGRAM_CHAT_ID", None)
    monkeypatch.setattr(radar.requests, "post", MagicMock(side_effect=AssertionError("network")))
    monkeypatch.chdir(tmp_path)


def test_shorten_only_adds_ellipsis_when_cut():
    assert radar.shorten("short") == "short"
    assert radar.shorten("x" * 100, limit=10) == "x" * 9 + "…"


def test_changed_lines_ignores_moved_lines():
    before = "Header\nPrice: $10\nWidget A\nFooter"
    after = "Header\nWidget A\nPrice: $8\nFooter\nWidget B"
    added, removed = radar.changed_lines(before, after)
    assert added == ["Price: $8", "Widget B"]
    assert removed == ["Price: $10"]


def test_changed_lines_keeps_lines_that_look_like_diff_headers():
    added, removed = radar.changed_lines("a\n-- note", "a\n++ note")
    assert added == ["++ note"] and removed == ["-- note"]


def test_build_alert_escapes_page_text_and_url():
    message = radar.build_alert("https://x.com/?a=1&b=<2>", ["Save <50% & more"], [])
    assert "Save &lt;50% &amp; more" in message
    assert 'href="https://x.com/?a=1&amp;b=&lt;2&gt;"' in message
    assert "Removed" not in message


def test_build_alert_counts_extra_lines():
    message = radar.build_alert("https://x.com", [f"line {i}" for i in range(8)], [])
    assert message.count("•") == radar.MAX_LINES
    assert "…and 3 more" in message


def test_process_url_first_run_saves_snapshot(monkeypatch, tmp_path):
    monkeypatch.setattr(radar, "fetch_page_text", lambda url: "hello")
    assert radar.process_url("https://x.com") is True
    assert (tmp_path / radar.get_snapshot_filename("https://x.com")).read_text() == "hello"


def test_process_url_alerts_on_change(monkeypatch, tmp_path):
    url = "https://x.com"
    (tmp_path / radar.get_snapshot_filename(url)).write_text("Price: $10", encoding="utf-8")
    monkeypatch.setattr(radar, "fetch_page_text", lambda u: "Price: $8")
    alerts = []
    monkeypatch.setattr(radar, "send_telegram_message", lambda m: alerts.append(m) or True)
    assert radar.process_url(url) is True
    assert "Price: $8" in alerts[0]
    assert (tmp_path / radar.get_snapshot_filename(url)).read_text() == "Price: $8"


def test_process_url_keeps_snapshot_when_alert_fails(monkeypatch, tmp_path):
    url = "https://x.com"
    snapshot = tmp_path / radar.get_snapshot_filename(url)
    snapshot.write_text("old", encoding="utf-8")
    monkeypatch.setattr(radar, "fetch_page_text", lambda u: "new")
    monkeypatch.setattr(radar, "send_telegram_message", lambda m: False)
    assert radar.process_url(url) is False
    assert snapshot.read_text() == "old"


def test_main_exits_non_zero_when_a_target_fails(monkeypatch):
    def fetch(url):
        if "down" in url:
            raise ConnectionError("down")
        return "ok"

    monkeypatch.setattr(radar, "TARGET_URLS", "https://up.com, https://down.com")
    monkeypatch.setattr(radar, "fetch_page_text", fetch)
    with pytest.raises(SystemExit) as exit_info:
        radar.main()
    assert exit_info.value.code == 1
