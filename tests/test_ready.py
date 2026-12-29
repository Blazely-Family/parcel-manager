"""Tests for nodes/ready.py: which expected parcels count for a nudge today."""

from datetime import date

from nodes.ledger import STATUS_COMING_TODAY, STATUS_ON_THE_WAY, apply_notice
from nodes.notice import ON_THE_WAY, Notice
from nodes.ready import ready_today

TODAY = date(2027, 1, 4)


def way(since):
    return {"status": STATUS_ON_THE_WAY, "on_the_way_since": since, "first_seen": "2026-12-01"}


def test_coming_today_always_counts():
    p = {"status": STATUS_COMING_TODAY, "first_seen": TODAY.isoformat()}
    assert ready_today([p], TODAY, 2) == [p]


def test_on_the_way_waits_the_set_days():
    assert ready_today([way("2027-01-03")], TODAY, 2) == []
    assert ready_today([way("2027-01-02")], TODAY, 2) == [way("2027-01-02")]
    assert ready_today([way("2027-01-04")], TODAY, 0) == [way("2027-01-04")]


def test_old_saved_parcel_uses_first_seen():
    p = {"status": STATUS_ON_THE_WAY, "first_seen": "2027-01-03"}
    assert ready_today([p], TODAY, 2) == []
    assert ready_today([p], date(2027, 1, 5), 2) == [p]


def test_ledger_keeps_first_on_the_way_date():
    n = Notice("Carrier", ON_THE_WAY, "Example Shop", "33TEST0000001", None, None)
    parcels = apply_notice({}, n, date(2027, 1, 1))
    parcels = apply_notice(parcels, n, date(2027, 1, 3))
    assert next(iter(parcels.values()))["on_the_way_since"] == "2027-01-01"
