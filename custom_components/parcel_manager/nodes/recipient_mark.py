"""Node: "the parcel from X is for Sam" -> that parcel is Sam's.

In:  the parcel list, the waiting marks, which parcel (shop and/or end of
     tracking number and/or item), the person's name as said, today
Out: new parcels / marks, the result (marks.MARKED / WAITING / WHICH_ONE /
     NOTHING) and how many listed parcels fit

Sets {"for": name, "for_source": "told"} through nodes/marks.py. What a
person says always beats what an email suggested (ledger.apply_notice never
overwrites a "told" name). No name given = NOTHING.
"""

from __future__ import annotations

from datetime import date

from .ledger import Parcels
from .marks import NOTHING, Marks, mark


def mark_for(
    parcels: Parcels,
    marks: Marks,
    shop: str | None,
    tracking_end: str | None,
    item: str | None,
    person: str | None,
    today: date,
) -> tuple[Parcels, Marks, str, int]:
    person = (person or "").strip()[:40]
    if not person:
        return parcels, marks, NOTHING, 0
    values = {"for": person, "for_source": "told"}
    return mark(parcels, marks, shop, tracking_end, item, values, today)
