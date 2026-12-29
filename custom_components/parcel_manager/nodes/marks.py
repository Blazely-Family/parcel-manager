"""Node: what people say about a parcel ("it's a surprise", "it's for Sam"),
put on the parcel it fits, or kept until that parcel turns up.

In:  the parcel list, the marks waiting for a parcel, which parcel was meant
     (shop and/or the end of the tracking number and/or an item), what to set
     on it (e.g. {"surprise": True} or {"for": "Sam", "for_source": "told"}),
     today
Out: new parcels / marks (inputs are never changed), the result and how
     many listed parcels fit

A waiting mark is {"shop", "tracking_end", "item", "made_on", "set"}. Marks
saved before "set" existed were all surprises, so a mark without it means
{"surprise": True}.

Rules
- Which parcel: ledger.fits (shop loosely, tracking end, item). A shop or an
  item must be given.
- Two or more listed parcels fit and no tracking_end: nothing changes and
  the answer is WHICH_ONE.
- None listed: the mark waits for the next parcel it fits, for MARK_DAYS
  days, and is used up by the first one.
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Any

from .ledger import Parcels, fits, tracking_tail

MARK_DAYS = 60
MARKED = "marked"  # a listed parcel now has it
WAITING = "waiting"  # none listed yet; the next one that fits will
WHICH_ONE = "which_one"  # more than one fits; need the tracking number's end
NOTHING = "nothing"  # no shop or item given

Marks = list[dict[str, Any]]


def what_it_sets(mark: dict[str, Any]) -> dict[str, Any]:
    """The values a waiting mark puts on its parcel."""
    return mark.get("set") or {"surprise": True}


def _given(text: str | None) -> bool:
    return bool(re.sub(r"[^a-z0-9]", "", (text or "").lower()))


def mark(
    parcels: Parcels,
    marks: Marks,
    shop: str | None,
    tracking_end: str | None,
    item: str | None,
    values: dict[str, Any],
    today: date,
) -> tuple[Parcels, Marks, str, int]:
    """Put `values` on the parcel that fits, or wait for it.

    Returns (parcels, marks, result, how_many_fit).
    """
    shop = (shop or "").strip()
    item = (item or "").strip() or None
    end = tracking_tail(tracking_end)
    if not _given(shop) and not _given(item):
        return parcels, marks, NOTHING, 0
    hits = [k for k, p in parcels.items() if fits(p, shop or None, end, item)]
    if len(hits) > 1 and not end:
        return parcels, marks, WHICH_ONE, len(hits)
    if hits:
        out = {k: dict(v) for k, v in parcels.items()}
        for k in hits:
            out[k].update(values)
        return out, list(marks), MARKED, len(hits)
    pending = {
        "shop": shop,
        "tracking_end": end,
        "item": item,
        "made_on": today.isoformat(),
        "set": dict(values),
    }
    return parcels, [*marks, pending], WAITING, 0


def apply_marks(parcels: Parcels, marks: Marks, today: date) -> tuple[Parcels, Marks]:
    """Use waiting marks on newly listed parcels; drop expired marks."""
    out = {k: dict(v) for k, v in parcels.items()}
    left: Marks = []
    for m in marks:
        if date.fromisoformat(m["made_on"]) + timedelta(days=MARK_DAYS) < today:
            continue
        values = what_it_sets(m)
        hit = next(
            (
                k
                for k, p in out.items()
                if any(p.get(f) != v for f, v in values.items())
                and fits(p, m.get("shop") or None, m.get("tracking_end") or "", m.get("item"))
            ),
            None,
        )
        if hit is None:
            left.append(m)
        else:
            out[hit].update(values)
    return out, left
