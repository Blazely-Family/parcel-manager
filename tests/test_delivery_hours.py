"""Tests for nodes/delivery_hours.py."""

from datetime import time

from nodes.delivery_hours import in_delivery_hours

S, E = time(7), time(18)


def test_day_window():
    assert in_delivery_hours(time(7), S, E)
    assert in_delivery_hours(time(17, 59), S, E)
    assert not in_delivery_hours(time(18), S, E)
    assert not in_delivery_hours(time(21, 16), S, E)
    assert not in_delivery_hours(time(6, 59), S, E)


def test_all_day_and_wrap():
    assert in_delivery_hours(time(3), S, S)
    assert in_delivery_hours(time(23), time(22), time(2))
    assert in_delivery_hours(time(1), time(22), time(2))
    assert not in_delivery_hours(time(12), time(22), time(2))
