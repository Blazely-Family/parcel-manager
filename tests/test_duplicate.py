"""Tests for nodes/duplicate.py (made-up data)."""

from datetime import date

from nodes import duplicate as d
from nodes.notice import AWAITING_COLLECTION, DELIVERED, ON_THE_WAY, Notice

TODAY = date(2027, 1, 4)


def n(kind, tracking="33TEST1", received=TODAY):
    return Notice("Example Post", kind, "Example Shop", tracking, None, received)


def test_second_copy_is_a_repeat():
    recent, done = d.remember(n(AWAITING_COLLECTION), TODAY, [], [])
    assert d.check(n(AWAITING_COLLECTION), TODAY, recent, done) == d.REPEAT
    assert d.check(n(DELIVERED), TODAY, recent, done) is None  # a new kind


def test_same_kind_another_day_is_new():
    recent, done = d.remember(n(ON_THE_WAY, received=date(2027, 1, 2)), date(2027, 1, 2), [], [])
    assert d.check(n(ON_THE_WAY), TODAY, recent, done) is None


def test_late_notice_after_delivered_is_dropped():
    recent, done = d.remember(n(DELIVERED), TODAY, [], [])
    assert d.check(n(ON_THE_WAY, received=date(2027, 1, 2)), TODAY, recent, done) == d.ALREADY_DELIVERED
    assert d.check(n(ON_THE_WAY, tracking=None), TODAY, recent, done) is None  # untracked: can't tell


def test_lists_forget_old_entries():
    recent, done = d.remember(n(DELIVERED), date(2026, 12, 1), [], [])
    recent, done = d.remember(n(ON_THE_WAY, tracking="33OTHER"), TODAY, recent, done)
    assert len(recent) == 1 and done == []


def test_copy_read_by_the_shop_reader_matches_the_carriers_copy():
    recent, done = d.remember(n(AWAITING_COLLECTION), TODAY, [], [])
    shop_copy = Notice("Shop email", AWAITING_COLLECTION, "Australia Post", "33TEST1", None, TODAY)
    assert d.check(shop_copy, TODAY, recent, done) == d.REPEAT
