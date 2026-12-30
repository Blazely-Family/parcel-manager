"""Tests for nodes/match.py and order/item handling. All shops, items and numbers are made up."""

from datetime import date

from nodes.duplicate import notice_key
from nodes.ledger import apply_notice, fits
from nodes.match import find_parcel, item_fits
from nodes.notice import COMING_TODAY, DELIVERED, ON_THE_WAY, Notice
from nodes.surprise import mark

TODAY = date(2027, 1, 4)


def n(kind, who="Example Shop", tracking=None, order=None, items=(), same_as=None):
    return Notice("Shop email", kind, who, tracking, None, TODAY, same_as=same_as,
                  contents=tuple(items), order=order)


def two_orders():
    p = apply_notice({}, n(ON_THE_WAY, order="111-0000001-0000001", items=["Rocket Socks Large"]), TODAY)
    return apply_notice(p, n(ON_THE_WAY, order="222-0000002-0000002", items=["Teapot Blue"]), TODAY)


def test_item_names_cut_short_still_fit():
    assert item_fits("Rocket Socks...", ["Rocket Socks Large"])
    assert item_fits("Rocket Socks Large Striped", ["Rocket Socks Large"])
    assert not item_fits("Socks", ["Rocket Socks Large"])  # too short to be sure
    assert not item_fits("Teapot", ["Rocket Socks Large"])


def test_two_parcels_from_one_shop_stay_apart():
    parcels = two_orders()
    assert len(parcels) == 2
    # Delivered by order number (no item in the subject) ends only that one.
    after = apply_notice(parcels, n(DELIVERED, order="222-0000002-0000002"), TODAY)
    assert [p["contents"] for p in after.values()] == [["Rocket Socks Large"]]
    # Delivered by item name only (cut short) ends only that one.
    after = apply_notice(parcels, n(DELIVERED, items=["Rocket Socks..."]), TODAY)
    assert [p["contents"] for p in after.values()] == [["Teapot Blue"]]


def test_shop_name_alone_never_picks_one_of_two():
    parcels = two_orders()
    assert find_parcel(parcels, n(DELIVERED)) is None
    assert apply_notice(parcels, n(DELIVERED), TODAY) == parcels


def test_one_order_two_parcels_needs_the_item():
    p = apply_notice({}, n(ON_THE_WAY, order="333-0000003-0000003", items=["Kite Red"]), TODAY)
    p = apply_notice(p, n(ON_THE_WAY, order="333-0000003-0000003", items=["Torch Small"]), TODAY)
    assert len(p) == 2
    assert find_parcel(p, n(DELIVERED, order="333-0000003-0000003")) is None
    key = find_parcel(p, n(DELIVERED, order="333-0000003-0000003", items=["Torch Small"]))
    assert p[key]["contents"] == ["Torch Small"]


def test_tracking_beats_the_readers_guess_and_generic_names_never_match():
    p = apply_notice({}, n(ON_THE_WAY, who="Real Shop", tracking="33TEST00000001"), TODAY)
    p = apply_notice(p, n(ON_THE_WAY, who="Other Shop", tracking="33TEST00000002"), TODAY)
    other = find_parcel(p, n(DELIVERED, tracking="33TEST00000002"))
    wrong_guess = n(DELIVERED, who="Online Seller", tracking="33TEST00000001", same_as=other)
    assert p[find_parcel(p, wrong_guess)]["tracking"] == "33TEST00000001"
    q = apply_notice({}, n(ON_THE_WAY, who="Online Seller"), TODAY)
    assert find_parcel(q, n(DELIVERED, who="Online Seller")) is None


def test_a_second_number_is_remembered():
    p = apply_notice({}, n(ON_THE_WAY, tracking="SHOPNUMBER001"), TODAY)
    p = apply_notice(p, n(COMING_TODAY, tracking="33TEST00000009", same_as="track:SHOPNUMBER001"), TODAY)
    assert find_parcel(p, n(DELIVERED, who="Online Seller", tracking="33TEST00000009")) == "track:SHOPNUMBER001"


def test_same_day_notices_for_two_items_are_not_copies():
    a = n(COMING_TODAY, items=["Rocket Socks Large"])
    b = n(COMING_TODAY, items=["Teapot Blue"])
    assert notice_key(a, TODAY) != notice_key(b, TODAY)


def test_surprise_by_shop_and_item_masks_only_that_parcel():
    parcels = two_orders()
    assert fits(next(iter(parcels.values())), "Example Shop", None, "Rocket Socks")
    out, marks, result, count = mark(parcels, [], "Example Shop", None, TODAY, item="Teapot")
    assert result == "marked" and count == 1
    assert [p["contents"] for p in out.values() if p.get("surprise")] == [["Teapot Blue"]]
    # Without the item, two fit: ask which one.
    assert mark(parcels, [], "Example Shop", None, TODAY)[2] == "which_one"
    # Marked before it's listed: only the parcel with that item becomes a surprise.
    _, pending, result, _ = mark({}, [], "Example Shop", None, TODAY, item="Teapot Blue")
    from nodes.surprise import apply_marks
    out, left = apply_marks(parcels, pending, TODAY)
    assert result == "waiting" and not left
    assert [p["contents"] for p in out.values() if p.get("surprise")] == [["Teapot Blue"]]


def test_consignment_number_matches_the_article_number_it_starts():
    from nodes.match import same_tracking
    p = apply_notice({}, n(ON_THE_WAY, tracking="33TST12345670100091090"), TODAY)
    assert find_parcel(p, n(DELIVERED, who="Online Seller", tracking="33TST1234567")) is not None
    assert same_tracking("33TST1234567", "33tst1234567 01000")
    assert not same_tracking("33TST1234", "33TST12345670100091090")  # too short to trust
