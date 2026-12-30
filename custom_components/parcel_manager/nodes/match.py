"""Node: which listed parcel a notice is about.

In:  the parcel list (key -> parcel dict) and a Notice
Out: find_parcel() -> the key of the listed parcel, or None for a new one
     item_fits() / is_generic_name() helpers, also used by surprise marking

Tried in order; the first step that picks out exactly one parcel wins.
1. The same tracking number, from any carrier or shop. A carrier's short
   consignment number and the longer article number that starts with it
   (AusPost does this) count as the same (same_tracking).
2. The same order number (shops like Amazon). One order can ship as several
   parcels: a "shipped" notice naming other items is a new parcel; if more
   than one is listed, the item name must pick one, else nothing matches
   (a delivered email then ends nothing, rather than the wrong parcel).
3. The same item name, from the same shop (or when the notice has no shop).
   Shops cut long names short ("Bunny vs Monkey..."), so one name only has
   to start the other.
4. same_as: the shop email reader's own match.
5. The same shop name, when one side has no tracking number and only one
   parcel fits. Generic names ("Online Seller") never match this way, nor
   does a parcel with a different order number or different items.
"""

from __future__ import annotations

import re
from typing import Any

from .notice import LABEL_CREATED, ON_THE_WAY, Notice

Parcels = dict[str, dict[str, Any]]

# Names carriers use when they don't know the shop: never a match on their own.
GENERIC_NAMES = {
    "onlineseller", "seller", "onlinestore", "onlineshop", "shop", "store",
    "sender", "merchant", "retailer", "unknown", "amazon", "amazoncomau",
}
_MIN_ITEM = 6
_SHIPPED = {LABEL_CREATED, ON_THE_WAY}  # notices that can start a new parcel of an order


def _norm(text: str | None) -> str:
    return re.sub(r"[^a-z0-9]", "", (text or "").lower())


def same_name(a: str | None, b: str | None) -> bool:
    """Loose name match: "Example Shop" == "exampleshop" == "Example-Shop"."""
    return bool(_norm(a)) and _norm(a) == _norm(b)


def is_generic_name(name: str | None) -> bool:
    return _norm(name) in GENERIC_NAMES


def item_fits(said: str | None, listed: list[str] | tuple[str, ...]) -> bool:
    """Does an item name fit any of a parcel's items? Either may be cut short."""
    a = _norm((said or "").replace("...", "").replace("…", ""))
    if len(a) < _MIN_ITEM:
        return False
    for item in listed or ():
        b = _norm(item.replace("...", "").replace("…", ""))
        if len(b) >= _MIN_ITEM and (a.startswith(b) or b.startswith(a)):
            return True
    return False


def _items_fit(notice_items: tuple[str, ...], parcel: dict[str, Any]) -> bool:
    return any(item_fits(i, parcel.get("contents") or []) for i in notice_items)


def _conflicts(notice: Notice, parcel: dict[str, Any]) -> bool:
    """Known to be a different parcel: another order, or other items."""
    if notice.order and parcel.get("orders") and notice.order not in parcel["orders"]:
        return True
    return bool(notice.contents and parcel.get("contents") and not _items_fit(notice.contents, parcel))


def _one(keys: list[str]) -> str | None:
    return keys[0] if len(keys) == 1 else None


_MIN_TRACKING_PREFIX = 10


def same_tracking(a: str | None, b: str | None) -> bool:
    """Same number, or one starts with the other (at least 10 characters).

    AusPost's consignment number (e.g. 33ABC1234567) starts its longer
    article number (33ABC123456701000910908); emails use either.
    """
    a = re.sub(r"[^A-Z0-9]", "", (a or "").upper())
    b = re.sub(r"[^A-Z0-9]", "", (b or "").upper())
    if not a or not b:
        return False
    short, long = sorted((a, b), key=len)
    return short == long or (len(short) >= _MIN_TRACKING_PREFIX and long.startswith(short))


def find_parcel(parcels: Parcels, notice: Notice) -> str | None:
    if notice.tracking:
        for k, p in parcels.items():
            if p.get("tracking") == notice.tracking or notice.tracking in (p.get("other_tracking") or []):
                return k
        loose = [
            k for k, p in parcels.items()
            if any(same_tracking(notice.tracking, t) for t in [p.get("tracking"), *(p.get("other_tracking") or [])])
        ]
        if len(loose) == 1:
            return loose[0]

    if notice.order:
        same_order = [k for k, p in parcels.items() if notice.order in (p.get("orders") or [])]
        if len(same_order) == 1:
            only = parcels[same_order[0]]
            new_shipment = notice.kind in _SHIPPED and notice.contents and only.get("contents") and not _items_fit(notice.contents, only)
            if not new_shipment:
                return same_order[0]
            return None
        if len(same_order) > 1:
            return _one([k for k in same_order if _items_fit(notice.contents, parcels[k])])

    if notice.contents:
        shop_ok = lambda p: (
            not notice.sender_name or is_generic_name(notice.sender_name)
            or same_name(p.get("sender_name"), notice.sender_name)
        )
        hit = _one([k for k, p in parcels.items() if shop_ok(p) and _items_fit(notice.contents, p)])
        if hit:
            return hit

    if notice.same_as and notice.same_as in parcels:
        return notice.same_as

    if notice.sender_name and not is_generic_name(notice.sender_name):
        return _one([
            k for k, p in parcels.items()
            if (notice.tracking is None or p.get("tracking") is None)
            and same_name(p.get("sender_name"), notice.sender_name)
            and not _conflicts(notice, p)
        ])
    return None
