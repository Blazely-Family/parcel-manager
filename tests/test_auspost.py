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
