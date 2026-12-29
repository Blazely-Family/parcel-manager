"""Tests for when nudges go out, the message and the open action."""

from datetime import date, time

from nodes.ledger import STATUS_COMING_TODAY, STATUS_ON_THE_WAY
from nodes.message import nudge_message
from nodes.notice import COMING_TODAY, DELIVERED, ON_THE_WAY, Notice
from nodes.nudge import morning_check_due, nudge_for_morning, nudge_for_notice
from nodes.open_action import action_id, opens_gate

TODAY = date(2027, 1, 4)
AT = time(8, 15)
ONE = [{"status": STATUS_ON_THE_WAY, "sender_name": "Example Shop"}]


def n(kind, by=None, received=TODAY):
    return Notice("Carrier", kind, None, None, by, received)


def test_morning_check_once_after_time():
    assert not morning_check_due(time(8, 14), AT, False)
    assert morning_check_due(time(8, 15), AT, False)
    assert morning_check_due(time(13, 0), AT, False)  # e.g. after a restart
    assert not morning_check_due(time(9, 0), AT, True)


def test_morning_nudge_needs_parcel_closed_gate_and_switch():
    assert nudge_for_morning(True, True, ONE)
    assert not nudge_for_morning(True, False, ONE)
    assert not nudge_for_morning(True, True, [])
    assert not nudge_for_morning(False, True, ONE)


def test_coming_today_after_morning_nudges_now():
    assert nudge_for_notice(True, True, True, n(COMING_TODAY), TODAY)


def test_before_morning_check_waits():
    assert not nudge_for_notice(True, True, False, n(COMING_TODAY), TODAY)


def test_on_the_way_only_when_due_today():
    assert nudge_for_notice(True, True, True, n(ON_THE_WAY, by=TODAY), TODAY)
    assert not nudge_for_notice(True, True, True, n(ON_THE_WAY, by=date(2027, 1, 8)), TODAY)


def test_old_email_or_open_gate_or_delivered_does_not_nudge():
    assert not nudge_for_notice(True, True, True, n(COMING_TODAY, received=date(2027, 1, 1)), TODAY)
    assert not nudge_for_notice(True, False, True, n(COMING_TODAY), TODAY)
    assert not nudge_for_notice(True, True, True, n(DELIVERED), TODAY)


def test_messages():
    assert nudge_message(ONE, "Front Gate") == (
        "Parcel expected",
        "A parcel from Example Shop is on its way. Front Gate is closed.",
    )
    two = [{"status": STATUS_COMING_TODAY}, {"status": STATUS_ON_THE_WAY}]
    assert nudge_message(two, "Gate")[1] == (
        "2 parcels are on their way, 1 of them today. Gate is closed."
    )


def test_only_todays_button_opens():
    assert opens_gate(action_id(TODAY), TODAY)
    assert not opens_gate(action_id(date(2027, 1, 3)), TODAY)
    assert not opens_gate("SOMETHING_ELSE", TODAY)


from nodes.nudge import gate_close_parcels

TODAY_P = {"status": STATUS_COMING_TODAY, "sender_name": "A"}
WAY_P = {"status": STATUS_ON_THE_WAY, "sender_name": "B"}


def close(old="closing", new="closed", now=time(12), last=None, enabled=True):
    return gate_close_parcels(enabled, old, new, [TODAY_P, WAY_P], now, AT, time(17), last, 30)


def test_gate_close_daytime_counts_both():
    assert close() == [TODAY_P, WAY_P]


def test_gate_close_evening_only_coming_today():
    assert close(now=time(18)) == [TODAY_P]
    assert close(now=time(7)) == [TODAY_P]


def test_gate_close_ignores_restarts_non_closes_and_cooldown():
    assert close(old="unavailable") == []
    assert close(old=None) == []
    assert close(old="closed") == []
    assert close(new="open") == []
    assert close(last=10) == []
    assert close(last=31) == [TODAY_P, WAY_P]
    assert close(enabled=False) == []
