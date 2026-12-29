"""Tests for the parcel list."""

from datetime import date

from nodes.ledger import (
    STATUS_COMING_TODAY,
    STATUS_ON_THE_WAY,
    age_out,
    apply_notice,
)
from nodes.notice import (
    COMING_TODAY,
    DELIVERED,
    EXCEPTION,
    LABEL_CREATED,
    ON_THE_WAY,
    RETURN,
    Notice,
)

MON, TUE = date(2027, 1, 4), date(2027, 1, 5)


def notice(kind, tracking="T1", who="Example Shop", by=None):
    return Notice("Carrier", kind, who, tracking, by, MON)


def test_on_the_way_adds_a_parcel():
    p = apply_notice({}, notice(ON_THE_WAY, by=date(2027, 1, 8)), MON)
    (parcel,) = p.values()
    assert parcel["status"] == STATUS_ON_THE_WAY
    assert parcel["by_date"] == "2027-01-08"


def test_delivered_removes_it():
    p = apply_notice({}, notice(ON_THE_WAY), MON)
    assert apply_notice(p, notice(DELIVERED), TUE) == {}


def test_delivered_without_number_matches_by_sender():
    p = apply_notice({}, notice(ON_THE_WAY), MON)
    assert apply_notice(p, notice(DELIVERED, tracking=None), TUE) == {}


def test_returns_change_nothing():
    p = apply_notice({}, notice(ON_THE_WAY), MON)
    assert apply_notice(p, notice(RETURN), MON) == p


def test_coming_today_then_on_the_way_same_day_stays_today():
    p = apply_notice({}, notice(COMING_TODAY), MON)
    p = apply_notice(p, notice(ON_THE_WAY), MON)
    assert next(iter(p.values()))["status"] == STATUS_COMING_TODAY


def test_label_moves_on_and_exception_keeps_status():
    p = apply_notice({}, notice(LABEL_CREATED), MON)
    p = apply_notice(p, notice(ON_THE_WAY), MON)
    p = apply_notice(p, notice(EXCEPTION), MON)
    assert next(iter(p.values()))["status"] == STATUS_ON_THE_WAY


def test_input_is_not_changed():
    p = apply_notice({}, notice(ON_THE_WAY), MON)
    before = {k: dict(v) for k, v in p.items()}
    apply_notice(p, notice(COMING_TODAY), MON)
    assert p == before


def test_coming_today_lapses_next_day():
    p = apply_notice({}, notice(COMING_TODAY), MON)
    assert next(iter(age_out(p, TUE, 7).values()))["status"] == STATUS_ON_THE_WAY


def test_forgotten_after_days_past_due():
    p = apply_notice({}, notice(ON_THE_WAY, by=date(2027, 1, 8)), MON)
    assert age_out(p, date(2027, 1, 15), 7) != {}
    assert age_out(p, date(2027, 1, 16), 7) == {}
    assert age_out(p, date(2027, 3, 1), 0) != {}


def test_contents_kept_and_never_wiped():
    from nodes.notice import ON_THE_WAY as _W, COMING_TODAY as _C
    first = Notice("Shop email", _W, "Example Shop", "33TEST0000002", None, None, contents=("Blue mug",))
    later = Notice("Australia Post", _C, "Example Shop", "33TEST0000002", None, None)
    parcels = apply_notice({}, first, date(2027, 1, 1))
    parcels = apply_notice(parcels, later, date(2027, 1, 3))
    assert next(iter(parcels.values()))["contents"] == ["Blue mug"]


def test_ready_to_collect_stays_until_delivered():
    from nodes.ledger import STATUS_READY_TO_COLLECT
    from nodes.expected import expected_parcels
    from nodes.notice import AWAITING_COLLECTION as _A, DELIVERED as _D, ON_THE_WAY as _W
    t = "33TEST0000003"
    parcels = apply_notice({}, Notice("Australia Post", _W, "Example Shop", t, None, None), date(2027, 1, 1))
    parcels = apply_notice(parcels, Notice("Australia Post", _A, None, t, None, None,
                                           collect_place="Example Post Shop", collect_by=date(2027, 1, 8)),
                           date(2027, 1, 3))
    p = next(iter(parcels.values()))
    assert p["status"] == STATUS_READY_TO_COLLECT and p["collect_place"] == "Example Post Shop"
    assert expected_parcels(parcels) == []  # not coming to the door: no gate nudges
    parcels = apply_notice(parcels, Notice("Australia Post", _W, None, t, None, None), date(2027, 1, 4))
    assert next(iter(parcels.values()))["status"] == STATUS_READY_TO_COLLECT
    assert apply_notice(parcels, Notice("Australia Post", _D, None, t, None, None), date(2027, 1, 5)) == {}


def test_missed_then_ready_then_delivered():
    from nodes.ledger import STATUS_MISSED, STATUS_READY_TO_COLLECT, STATUS_COMING_TODAY, age_out
    from nodes.expected import expected_parcels
    from nodes.notice import ATTEMPTED as _M, AWAITING_COLLECTION as _A, COMING_TODAY as _C, DELIVERED as _D
    t = "33TEST0000004"
    mk = lambda kind: Notice("Australia Post", kind, "Example Shop", t, None, None)
    parcels = apply_notice({}, mk(_C), date(2027, 1, 4))
    parcels = apply_notice(parcels, mk(_M), date(2027, 1, 4))
    assert next(iter(parcels.values()))["status"] == STATUS_MISSED
    assert expected_parcels(parcels) == []  # no gate nudges while missed
    assert age_out(parcels, date(2027, 3, 1), 7) != {}  # never forgotten
    again = apply_notice(parcels, mk(_C), date(2027, 1, 5))  # second attempt
    assert next(iter(again.values()))["status"] == STATUS_COMING_TODAY
    parcels = apply_notice(parcels, mk(_A), date(2027, 1, 4))
    assert next(iter(parcels.values()))["status"] == STATUS_READY_TO_COLLECT
    assert apply_notice(parcels, mk(_D), date(2027, 1, 6)) == {}
