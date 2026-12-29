"""Tests for nodes/email_verdict.py (made-up data)."""

from datetime import date

from nodes import email_verdict as ev
from nodes.notice import COMING_TODAY, Email, Notice

EMAIL = Email("Example Shop <orders@shop.example>", "Your code is 123456", "body", date(2027, 1, 4))


def test_ignored_holds_no_subject_or_body():
    v = ev.verdict(ev.NO_DELIVERY_WORDS, EMAIL)
    assert v == {
        "result": "ignored",
        "reason": "no_delivery_words",
        "detail": "No delivery words, so not sent to the shop email reader",
        "from": "shop.example",
    }
    assert "123456" not in str(v)


def test_read_notice_and_surprise_hides_sender():
    n = Notice("Shop email", COMING_TODAY, "Example Shop", None, None, None)
    v = ev.verdict(ev.SHOP_NOTICE, EMAIL, n, surprise=True)
    assert v["result"] == "read" and v["kind"] == "coming_today" and v["from"] is None
    assert "Example Shop" not in str(v)


def test_shop_reason():
    assert ev.shop_reason(None) == ev.READER_FAILED
    assert ev.shop_reason({"is_delivery_update": False}) == ev.READER_SAID_NO
    assert ev.shop_reason({"is_delivery_update": True, "status": "x"}) == ev.READER_BAD_STATUS


def test_bare_address():
    assert ev.verdict(ev.NO_SHOP_READER, Email("x@Mail.Example", "", "", None))["from"] == "mail.example"
