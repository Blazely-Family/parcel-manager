"""Tests for the Australia Post reader. All shops and numbers are made up."""

from datetime import date

from nodes.carriers import read_notice
from nodes.notice import (
    ATTEMPTED,
    AWAITING_COLLECTION,
    COMING_TODAY,
    DELIVERED,
    ON_THE_WAY,
    RETURN,
    UNKNOWN,
    Email,
)

SENDER = "Australia Post <noreply@notifications.auspost.com.au>"


def mail(subject, text="", sender=SENDER):
    return Email(sender=sender, subject=subject, text=text, received=date(2027, 1, 4))


def test_on_its_way_with_number_and_date():
    n = read_notice(
        mail(
            "Your parcel from Example Shop is on its way",
            "Tracking number: 33ABC1234567890\nExpected delivery: By Friday 08 Jan 2027",
        )
    )
    assert n.kind == ON_THE_WAY
    assert n.sender_name == "Example Shop"
    assert n.tracking == "33ABC1234567890"
    assert n.by_date == date(2027, 1, 8)


def test_long_month_and_ordinal_date():
    n = read_notice(mail("Your parcel is on its way", "Estimated delivery: by 8th January 2027"))
    assert n.by_date == date(2027, 1, 8)


def test_delivered():
    n = read_notice(mail("Your parcel from Example Shop has been delivered"))
    assert n.kind == DELIVERED
    assert n.sender_name == "Example Shop"


def test_returns_are_not_incoming():
    assert read_notice(mail("Your parcel is being returned to Sample Store")).kind == RETURN
    assert read_notice(mail("Your parcel has been returned to Sample Store")).kind == RETURN


def test_coming_today_and_out_for_delivery():
    assert read_notice(mail("Your delivery is coming today")).kind == COMING_TODAY
    assert read_notice(mail("Your parcel is out for delivery")).kind == COMING_TODAY


def test_attempted_and_collection():
    assert read_notice(mail("We attempted to deliver your parcel")).kind == ATTEMPTED
    assert read_notice(mail("Your parcel is ready to collect")).kind == AWAITING_COLLECTION


def test_kind_falls_back_to_body():
    n = read_notice(mail("An update about your delivery", "Good news, it's on its way."))
    assert n.kind == ON_THE_WAY


def test_unknown_kind():
    assert read_notice(mail("Rate your experience")).kind == UNKNOWN


def test_other_senders_are_ignored():
    assert read_notice(mail("Your parcel is on its way", sender="shop@example.com")) is None
    assert read_notice(mail("on its way", sender="x@auspost.com.au.example.com")) is None


# ---- ready to collect -------------------------------------------------------

from nodes.carriers.auspost import collect_by, collect_place  # noqa: E402
from nodes.notice import Email as _Email  # noqa: E402


def collect_mail(subject, text, received=date(2027, 1, 4)):
    return _Email("Australia Post <noreply@notifications.auspost.com.au>", subject, text, received)


def test_ready_to_collect_reads_place_and_date():
    n = read_notice(collect_mail(
        "Your parcel from Example Shop is ready to collect",
        "Tracking number: 33TEST0000001\nCollect from: Example Post Shop\nCollect by: Fri 8 Jan",
    ))
    assert n.kind == AWAITING_COLLECTION
    assert n.collect_place == "Example Post Shop"
    assert n.collect_by == date(2027, 1, 8)


def test_place_stops_before_the_date_and_drops_odd_text():
    assert collect_place("Collect it from Example Post Shop by 8 January 2027") == "Example Post Shop"
    assert collect_place("Collect from: <b>{{ hack }}</b>") is None
    assert collect_place("Nothing about where") is None


def test_collect_by_without_year_rolls_over():
    assert collect_by("Collect by 2 Jan", date(2026, 12, 29)) == date(2027, 1, 2)
    assert collect_by("no date here", date(2026, 12, 29)) is None


def test_missed_you_but_ready_to_collect_counts_as_collect():
    n = read_notice(collect_mail("We missed you - your parcel is ready to collect", ""))
    assert n.kind == AWAITING_COLLECTION


def test_ready_to_collect_real_layout():
    """Laid out like a real AusPost email (made-up place and number)."""
    from nodes.notice import AWAITING_COLLECTION, Email
    from nodes.carriers.auspost import read

    text = (
        "Australia Post Please collect it by . VIEW ONLINE Awaiting collection From Online Seller "
        "Tracking number: 33TEST0000123 Collect from: Example Post Office 1 EXAMPLE ST "
        "EXAMPLETOWN TAS 7000 Collect by: ID required: Proof of identity Size: 10 x 10 x 10cm"
    )
    n = read(Email("Australia Post <noreply@notifications.auspost.com.au>",
                   "Your parcel from Online Seller is ready to collect", text, None))
    assert n.kind == AWAITING_COLLECTION
    assert n.tracking == "33TEST0000123"
    assert n.collect_place and n.collect_place.startswith("Example Post Office")
    assert n.collect_by is None


def test_collected_counts_as_delivered():
    assert read_notice(mail("Your parcel from Example Shop has been collected")).kind == DELIVERED
    assert read_notice(mail("Your parcel update", "You've picked up your parcel from Sampletown Post Office")).kind == DELIVERED
