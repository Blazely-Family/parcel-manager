"""Tests for nodes/surprise.py and nodes/surprise_reply.py."""

from datetime import date

from nodes.answer import spoken_answer
from nodes.message import nudge_message
from nodes.surprise import (
    MARKED, NOTHING, WAITING, WHICH_ONE, apply_marks, mark, mask, mask_notice,
)
from nodes.surprise_reply import surprise_reply

TODAY = date(2027, 1, 4)


def parcel(shop, tracking, **extra):
    return {"status": "coming_today", "sender_name": shop, "tracking": tracking,
            "contents": ["Blue mug"], **extra}


def test_marks_listed_parcel_loosely():
    parcels = {"a": parcel("Example Shop", "33TEST0001234"), "b": parcel("Other", "33TEST0009999")}
    out, marks, result, fits = mark(parcels, [], "example-shop", None, TODAY)
    assert result == MARKED and fits == 1 and marks == []
    assert out["a"]["surprise"] and not out["b"].get("surprise")
    assert not parcels["a"].get("surprise")  # input untouched


def test_two_from_one_shop_needs_tracking_end():
    parcels = {"a": parcel("Example Shop", "33TEST0001234"), "b": parcel("Example Shop", "33TEST0005678")}
    out, _, result, fits = mark(parcels, [], "Example Shop", None, TODAY)
    assert result == WHICH_ONE and fits == 2 and out is parcels
    out, _, result, _ = mark(parcels, [], "Example Shop", "5678", TODAY)
    assert result == MARKED and out["b"]["surprise"] and not out["a"].get("surprise")


def test_next_one_from_shop_waits_then_applies_once():
    _, marks, result, _ = mark({}, [], "Example Shop", None, TODAY)
    assert result == WAITING and len(marks) == 1
    parcels = {"a": parcel("Example Shop", "33TEST0001234")}
    out, left = apply_marks(parcels, marks, TODAY)
    assert out["a"]["surprise"] and left == []


def test_pending_mark_expires():
    _, marks, _, _ = mark({}, [], "Example Shop", None, date(2026, 10, 1))
    _, left = apply_marks({}, marks, TODAY)
    assert left == []


def test_no_shop_does_nothing():
    assert mark({}, [], "  ", None, TODAY)[2] == NOTHING


def test_mask_hides_everything_but_the_parcel():
    m = mask(parcel("Example Shop", "33TEST0001234", surprise=True))
    assert m["sender_name"] is None and m["tracking"] is None and m["contents"] == []
    assert m["status"] == "coming_today"
    assert spoken_answer([m], TODAY) == "Coming today: a parcel."
    assert "Example" not in nudge_message([m], "Gate")[1]
    plain = parcel("Example Shop", "33TEST0001234")
    assert mask(plain) is plain


def test_mask_notice_hides_subject():
    n = mask_notice({"kind": "on_the_way", "sender_name": "Example Shop",
                     "tracking": "33TEST0001234", "subject": "Your Example Shop order shipped"})
    assert n["sender_name"] is None and n["tracking"] is None and "Example" not in n["subject"]


def test_replies():
    assert "next parcel from Example Shop" in surprise_reply(WAITING, "Example Shop", 0)
    assert surprise_reply(WHICH_ONE, "Example Shop", 2).endswith("?")
    assert surprise_reply(NOTHING, "", 0).endswith("?")
    assert "surprise" in surprise_reply(MARKED, "Example Shop", 1)
