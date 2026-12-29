"""Tests for nodes/missed_alert.py and nodes/delivered_away.py (made-up data)."""

from datetime import date

from nodes.delivered_away import (
    delivered_away_due,
    delivered_message,
)
from nodes.missed_alert import (
    missed_alert_due,
    missed_message,
)
from nodes.notice import (
    ATTEMPTED,
    ON_THE_WAY,
    COMING_TODAY,
    DELIVERED,
    Notice,
)

TODAY = date(2027, 1, 4)


def _notice(kind, received=TODAY, who="Example Shop"):
    return Notice("Example Post", kind, who, "33TEST1", None, received)


def test_missed_alert_only_for_todays_missed_notice():
    assert missed_alert_due(True, _notice(ATTEMPTED), TODAY)
    assert missed_alert_due(True, _notice(ATTEMPTED, received=None), TODAY)
    assert not missed_alert_due(False, _notice(ATTEMPTED), TODAY)
    assert not missed_alert_due(True, _notice(ATTEMPTED, date(2026, 6, 1)), TODAY)
    assert not missed_alert_due(True, _notice(COMING_TODAY), TODAY)


def test_missed_message_home_away_and_unknown():
    p = {"sender_name": "Example Shop"}
    assert missed_message(p, True)[1] == (
        "Oh no, it looks like we've missed a parcel from Example Shop. "
        "I'll let you know when it's ready to pick up."
    )
    assert missed_message(p, None) == missed_message(p, True)
    assert missed_message(p, False)[1].startswith(
        "Oh no, a parcel from Example Shop came while everyone was out."
    )
    assert "missed a parcel." in missed_message({"sender_name": None}, True)[1]


def test_delivered_away_only_when_sure_nobody_home():
    n = _notice(DELIVERED)
    assert delivered_away_due(True, n, TODAY, False)
    assert not delivered_away_due(True, n, TODAY, True)
    assert not delivered_away_due(True, n, TODAY, None)
    assert not delivered_away_due(False, n, TODAY, False)
    assert not delivered_away_due(True, _notice(DELIVERED, date(2026, 6, 1)), TODAY, False)
    assert not delivered_away_due(True, _notice(ATTEMPTED), TODAY, False)


def test_delivered_message_names():
    n = _notice(DELIVERED)
    assert delivered_message({"sender_name": "Other Shop"}, n, False)[1] == (
        "A parcel from Other Shop was delivered while everyone was out."
    )
    assert delivered_message(None, n, False)[1].startswith("A parcel from Example Shop")
    assert delivered_message({"sender_name": None}, n, False)[1].startswith("A parcel from Example Shop")
    assert delivered_message({"sender_name": "Other Shop"}, n, True)[1] == (
        "A parcel was delivered while everyone was out."
    )


def test_no_delivered_while_out_for_a_parcel_waiting_to_collect():
    n = _notice(DELIVERED)
    assert not delivered_away_due(True, n, TODAY, False, status_before="ready_to_collect")
    assert delivered_away_due(True, n, TODAY, False, status_before=ON_THE_WAY)
    assert delivered_away_due(True, n, TODAY, False, status_before=ATTEMPTED)
