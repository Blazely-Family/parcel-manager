"""Node: surprise parcels - remembered, and hidden wherever they're shown.

In:  the parcel list, the waiting marks, a shop name (and optionally the end
     of a tracking number, an item, and who it's for), today
Out: new parcels / marks (inputs are never changed), or a masked copy of a
     parcel for showing

Marking is nodes/marks.py with {"surprise": True} (plus {"for": name,
"for_source": "told"} for "a surprise for Sam"): it flags the listed parcel
it fits or waits for "the next one from X".

Rules
- A shop name is needed (voice: "the parcel from X is a surprise").
- Two or more listed parcels fit and no tracking_end: WHICH_ONE.
- A surprise parcel still counts for the gate. mask() strips the shop,
  contents, tracking number and who it's for, so it shows up as just
  "a parcel". Hiding who it's for matters: "a parcel for Sam" would give
  it away.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from .ledger import Parcels
from .marks import (  # noqa: F401  (results are part of this node's outputs)
    MARK_DAYS,
    MARKED,
    NOTHING,
    WAITING,
    WHICH_ONE,
    Marks,
    apply_marks,
    what_it_sets,
)
from .marks import mark as _mark


def mark(
    parcels: Parcels,
    marks: Marks,
    shop: str,
    tracking_end: str | None,
    today: date,
    item: str | None = None,
    for_person: str | None = None,
) -> tuple[Parcels, Marks, str, int]:
    """Mark the parcel(s) from this shop (and with this item, when given) as a surprise.

    Returns (parcels, marks, result, how_many_fit).
    """
    if not (shop or "").strip():
        return parcels, marks, NOTHING, 0
    values: dict[str, Any] = {"surprise": True}
    if (for_person or "").strip():
        values.update({"for": for_person.strip()[:40], "for_source": "told"})
    return _mark(parcels, marks, shop, tracking_end, item, values, today)


def is_surprise_mark(m: dict[str, Any]) -> bool:
    return bool(what_it_sets(m).get("surprise"))


def without_surprises(marks: Marks) -> Marks:
    """Clear surprises: drop surprise marks, keep what else they said (who it's for)."""
    out: Marks = []
    for m in marks:
        rest = {k: v for k, v in what_it_sets(m).items() if k != "surprise"}
        if rest:
            out.append({**m, "set": rest})
    return out


def mask(parcel: dict[str, Any]) -> dict[str, Any]:
    """A copy safe to show: a surprise loses its shop, contents, tracking and who it's for."""
    if not parcel.get("surprise"):
        return parcel
    return {
        **parcel,
        "sender_name": None,
        "contents": [],
        "tracking": None,
        "key": "surprise",
        "for": None,
        "for_source": None,
    }


def mask_notice(notice: dict[str, Any]) -> dict[str, Any]:
    """The "last notice" summary for a surprise parcel: kind and date only."""
    return {
        **notice,
        "sender_name": None,
        "tracking": None,
        "subject": "A surprise parcel",
        "surprise": True,
    }
