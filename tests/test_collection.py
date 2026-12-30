"""Tests for nodes/collection.py: ready-to-collect alerts."""

from datetime import date

from nodes.collection import collection_alert_due, collection_message
from nodes.notice import AWAITING_COLLECTION, COMING_TODAY, Notice
from nodes.surprise import mask

TODAY = date(2027, 1, 4)


def n(kind=AWAITING_COLLECTION, received=TODAY):
    return Notice("Australia Post", kind, None, None, None, received)


def test_due_only_for_fresh_collect_notices_with_nudges_on():
    assert collection_alert_due(True, n(), TODAY)
    assert collection_alert_due(True, n(received=None), TODAY)
    assert not collection_alert_due(False, n(), TODAY)
    assert not collection_alert_due(True, n(COMING_TODAY), TODAY)
    assert not collection_alert_due(True, n(received=date(2027, 1, 1)), TODAY)


def test_message_with_and_without_details():
    full = {"sender_name": "Example Shop", "collect_place": "Example Post Shop", "collect_by": "2027-01-08"}
    assert collection_message(full, TODAY) == (
        "Parcel ready to collect",
        "A parcel from Example Shop is ready to collect from Example Post Shop, by Friday 8 January.",
    )
    assert collection_message(None, TODAY)[1] == "A parcel is ready to collect."
    assert collection_message({"collect_by": "2027-01-05"}, TODAY)[1] == "A parcel is ready to collect, by tomorrow."


def test_surprise_stays_hidden():
    p = mask({"sender_name": "Example Shop", "surprise": True, "collect_place": "Example Post Shop"})
    assert "Example Shop" not in collection_message(p, TODAY)[1]


# ---- reminders, "I've picked it up", tracking ends ---------------------------

from nodes.answer import spoken_answer  # noqa: E402
from nodes.collected import COLLECTED, NONE_WAITING, WHICH_ONE, collected_reply, mark_collected  # noqa: E402
from nodes.collection import reminder_due, waiting_parcels  # noqa: E402
from nodes.reminder_words import plain_line  # noqa: E402
from nodes.tracking_end import tracking_end, tracking_end_spoken  # noqa: E402


def waiting(shop, tracking, **extra):
    return {"status": "ready_to_collect", "sender_name": shop, "tracking": tracking, **extra}


def test_reminder_lists_waiting_soonest_first():
    parcels = {"a": waiting("A", "33TEST0001111", collect_by="2027-01-09"),
               "b": waiting("B", "33TEST0002222", collect_by="2027-01-06"),
               "c": {"status": "on_the_way", "sender_name": "C"}}
    assert [p["sender_name"] for p in waiting_parcels(parcels)] == ["B", "A"]
    assert plain_line(waiting_parcels(parcels), TODAY) == "There are still 2 parcels waiting to be picked up."
    one = [waiting("A", None, collect_by="2027-01-02")]
    assert plain_line(one, TODAY) == "There's still a parcel from A waiting to be picked up, which was due by Saturday 2 January."


def test_no_reminder_on_the_day_the_alert_went_out():
    one = [waiting("A", None)]
    assert not reminder_due(True, one, TODAY.isoformat(), TODAY)
    assert reminder_due(True, one, "2000-01-01", TODAY)
    assert reminder_due(True, one, None, TODAY)
    assert not reminder_due(True, [], None, TODAY)
    assert not reminder_due(False, one, None, TODAY)


def test_mark_collected_by_shop_or_tracking_end():
    parcels = {"a": waiting("Example Shop", "33TEST0001111"), "b": waiting("Example Shop", "33TEST0002222"),
               "c": {"status": "coming_today", "sender_name": "Other", "tracking": "33TEST0003333"}}
    assert mark_collected(parcels, "Example Shop", None)[1:] == (WHICH_ONE, 2)
    out, result, _ = mark_collected(parcels, None, "2222")
    assert result == COLLECTED and set(out) == {"a", "c"}
    assert mark_collected(parcels, "Other", None)[1] == NONE_WAITING  # not waiting at a pick-up point
    assert mark_collected(parcels, None, None)[1] == NONE_WAITING
    assert collected_reply(WHICH_ONE, 2).endswith("?")


def test_tracking_end():
    assert tracking_end("33TEST 000 0908") == "0908"
    assert tracking_end_spoken("33TEST0000908") == "0, 9, 0, 8"
    assert tracking_end(None) is None and tracking_end_spoken(None) is None


def test_answer_mentions_waiting():
    w = [waiting("Example Shop", None, collect_place="Example Post Shop")]
    assert spoken_answer([], TODAY, w) == (
        "No parcels are on their way. Waiting to be collected: a parcel from Example Shop at Example Post Shop."
    )


def test_missed_can_be_marked_collected_and_is_spoken():
    from nodes.collection import missed_parcels
    parcels = {"a": {"status": "missed", "sender_name": "Example Shop", "tracking": "33TEST0001111"}}
    assert len(missed_parcels(parcels)) == 1
    assert mark_collected(parcels, "Example Shop", None)[1] == COLLECTED
    assert spoken_answer([], TODAY, [], list(parcels.values())) == (
        "No parcels are on their way. Missed delivery, not ready to pick up yet: a parcel from Example Shop."
    )
