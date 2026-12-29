"""Tests for the spoken summary."""

from datetime import date

from nodes.answer import spoken_answer

MON = date(2027, 1, 4)


def test_nothing():
    assert spoken_answer([], MON) == "No parcels are on their way."


def test_today_and_later():
    parcels = [
        {"status": "coming_today", "sender_name": "Example Shop", "by_date": "2027-01-04"},
        {"status": "on_the_way", "sender_name": "Sample Store", "by_date": "2027-01-05"},
        {"status": "on_the_way", "sender_name": None, "by_date": None},
    ]
    assert spoken_answer(parcels, MON) == (
        "Coming today: a parcel from Example Shop. Also on its way: a parcel from"
        " Sample Store, due by tomorrow and a parcel."
    )


def test_overdue():
    parcels = [{"status": "on_the_way", "sender_name": "X", "by_date": "2027-01-01"}]
    assert spoken_answer(parcels, MON).endswith("a parcel from X, overdue.")
