"""Node: surprise parcels - remembered, and hidden wherever they're shown.

In:  the parcel list, the surprise marks, a shop name (and optionally the end
     of a tracking number), today
Out: new parcels / marks (inputs are never changed), or a masked copy of a
     parcel for showing

A mark is {"shop", "tracking_end", "made_on"}. Marking either flags the
listed parcels it fits (parcel["surprise"] = True) or, when none is listed
yet, waits for "the next one from X" as a pending mark.

Rules
- Shop names match loosely (ledger.same_name); tracking_end must be the end
  of the parcel's tracking number.
- Two or more listed parcels fit and no tracking_end: nothing is marked and
  the answer is WHICH_ONE, so the speaker can give the number's last digits.
- A pending mark is used up by the first parcel it fits, and expires after
  MARK_DAYS days.
- A surprise parcel still counts for the gate. mask() strips the shop,
  contents and tracking number, so it shows up as just "a parcel".
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Any

from .ledger import Parcels, fits, tracking_tail

MARK_DAYS = 60
MARKED = "marked"  # a listed parcel is now a surprise
WAITING = "waiting"  # none listed yet; the next one that fits will be
WHICH_ONE = "which_one"  # more than one fits; need the tracking number's end
NOTHING = "nothing"  # no shop name given

Marks = list[dict[str, Any]]


def _end(text: str | None) -> str:
    return tracking_tail(text)


def _fits(parcel: dict[str, Any], shop: str, tracking_end: str, item: str | None = None) -> bool:
    return bool(shop) and fits(parcel, shop, tracking_end, item)


def mark(
    parcels: Parcels,
    marks: Marks,
    shop: str,
    tracking_end: str | None,
    today: date,
    item: str | None = None,
) -> tuple[Parcels, Marks, str, int]:
    """Mark the parcel(s) from this shop (and with this item, when given) as a surprise.

    Returns (parcels, marks, result, how_many_fit).
    """
    shop = (shop or "").strip()
    end = _end(tracking_end)
    if not re.sub(r"[^a-z0-9]", "", shop.lower()):
        return parcels, marks, NOTHING, 0
    item = (item or "").strip() or None
    fits = [k for k, p in parcels.items() if _fits(p, shop, end, item)]
    if len(fits) > 1 and not end:
        return parcels, marks, WHICH_ONE, len(fits)
    if fits:
        out = {k: dict(v) for k, v in parcels.items()}
        for k in fits:
            out[k]["surprise"] = True
        return out, list(marks), MARKED, len(fits)
    pending = [*marks, {"shop": shop, "tracking_end": end, "item": item, "made_on": today.isoformat()}]
    return parcels, pending, WAITING, 0


def apply_marks(parcels: Parcels, marks: Marks, today: date) -> tuple[Parcels, Marks]:
    """Use pending marks on newly listed parcels; drop expired marks."""
    out = {k: dict(v) for k, v in parcels.items()}
    left: Marks = []
    for m in marks:
        if date.fromisoformat(m["made_on"]) + timedelta(days=MARK_DAYS) < today:
            continue
        hit = next(
            (k for k, p in out.items() if not p.get("surprise") and _fits(p, m["shop"], m.get("tracking_end") or "", m.get("item"))),
            None,
        )
        if hit is None:
            left.append(m)
        else:
            out[hit]["surprise"] = True
    return out, left


def mask(parcel: dict[str, Any]) -> dict[str, Any]:
    """A copy safe to show: a surprise loses its shop, contents and tracking."""
    if not parcel.get("surprise"):
        return parcel
    return {**parcel, "sender_name": None, "contents": [], "tracking": None, "key": "surprise"}


def mask_notice(notice: dict[str, Any]) -> dict[str, Any]:
    """The "last notice" summary for a surprise parcel: kind and date only."""
    return {
        **notice,
        "sender_name": None,
        "tracking": None,
        "subject": "A surprise parcel",
        "surprise": True,
    }
