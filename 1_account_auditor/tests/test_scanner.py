from collections import defaultdict
from datetime import datetime

import pytest
import scanner


def headers(sender, date="Mon, 01 Dec 2026 10:00:00 +1300", unsubscribe=None, post=None):
    lines = [f"From: {sender}", f"Date: {date}"]
    if unsubscribe:
        lines.append(f"List-Unsubscribe: {unsubscribe}")
    if post:
        lines.append(f"List-Unsubscribe-Post: {post}")
    return ("\r\n".join(lines) + "\r\n\r\n").encode()


@pytest.mark.parametrize(
    "address, expected",
    [
        ("news@mail.shop.com", "shop.com"),
        ("hello@shop.com", "shop.com"),
        ("deals@email.store.co.nz", "store.co.nz"),
        ("info@store.co.nz", "store.co.nz"),
        ("a@x.gov.uk", "x.gov.uk"),
        ("a@news.example.io", "example.io"),
    ],
)
def test_company_domain_merges_subdomains(address, expected):
    assert scanner.company_domain(address) == expected


def test_parse_list_unsubscribe_prefers_https_and_mailto():
    value = "<mailto:unsub@shop.com?subject=stop>,\r\n <https://shop.com/u?id=1>, <http://old.shop.com/u>"
    assert scanner.parse_list_unsubscribe(value) == ("https://shop.com/u?id=1", "mailto:unsub@shop.com?subject=stop")


def test_parse_list_unsubscribe_empty():
    assert scanner.parse_list_unsubscribe(None) == (None, None)
    assert scanner.parse_list_unsubscribe("garbage") == (None, None)


def test_add_message_groups_and_keeps_newest_link():
    companies = {}
    scanner.add_message(
        companies,
        headers("Shop <news@mail.shop.com>", "Mon, 01 Dec 2026 10:00:00 +0000", "<https://shop.com/old>"),
    )
    scanner.add_message(
        companies,
        headers(
            "orders@shop.com",
            "Fri, 12 Dec 2026 10:00:00 +0000",
            "<https://shop.com/new>",
            "List-Unsubscribe=One-Click",
        ),
    )
    scanner.add_message(companies, headers("Shop <news@mail.shop.com>", "Sat, 01 Nov 2026 10:00:00 +0000", "<https://shop.com/older>"))

    shop = companies["shop.com"]
    assert shop.emails == 3
    assert shop.senders == {"news@mail.shop.com", "orders@shop.com"}
    assert shop.unsubscribe_url == "https://shop.com/new"
    assert shop.one_click is True
    assert shop.last_seen == datetime(2026, 12, 12, 10, 0)


def test_add_message_ignores_missing_sender_and_bad_date():
    companies = {}
    scanner.add_message(companies, b"Subject: hi\r\n\r\n")
    scanner.add_message(companies, headers("a@b.com", date="not a date"))
    assert list(companies) == ["b.com"]
    assert companies["b.com"].last_seen is None


def test_render_report_escapes_and_filters_links():
    evil = scanner.Company(
        domain="<script>.com",
        emails=2,
        senders={"x"},
        unsubscribe_url="https://ok.com/u?a=1&b=2",
        delete_url="javascript:alert(1)",
    )
    page = scanner.render_report([evil], scanned=10, generated=datetime(2026, 12, 14))
    assert "<script>.com" not in page and "&lt;script&gt;.com" in page
    assert 'href="https://ok.com/u?a=1&amp;b=2"' in page
    assert "javascript:" not in page
    assert "10 most recent" in page


def test_render_report_mailto_fallback():
    c = scanner.Company(domain="a.com", emails=1, unsubscribe_mailto="mailto:stop@a.com")
    assert 'href="mailto:stop@a.com"' in scanner.render_report([c], scanned=1)


def test_fetch_query_does_not_mark_email_read():
    assert "BODY.PEEK" in scanner.FETCH_QUERY


class FakeIMAP:
    def __init__(self, server):
        self.selected = None
        self.fetches = defaultdict(int)

    def login(self, account, password):
        pass

    def select(self, mailbox, readonly=False):
        self.selected = (mailbox, readonly)

    def search(self, charset, criteria):
        return "OK", [b"1 2"]

    def fetch(self, ids, query):
        return "OK", [(b"1", headers("a@news.a.com", unsubscribe="<https://a.com/u>")), b")", (b"2", headers("b@b.com"))]

    def logout(self):
        pass


def test_scan_inbox_is_read_only(monkeypatch):
    fake = {}

    def make(server):
        fake["imap"] = FakeIMAP(server)
        return fake["imap"]

    monkeypatch.setattr(scanner.imaplib, "IMAP4_SSL", make)
    companies, scanned = scanner.scan_inbox("imap.test", "me", "pw")
    assert fake["imap"].selected == ("INBOX", True)
    assert scanned == 2
    assert companies["a.com"].unsubscribe_url == "https://a.com/u"
