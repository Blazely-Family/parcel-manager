"""Node: parcel list -> the parcels worth opening the gate for.

In:  the parcel list
Out: the parcels that are on the way or coming today, coming-today first,
     then by "expected by" date (earliest first, undated last)

A parcel whose label has only just been created isn't counted: nothing has
shipped yet, so there's no point opening the gate for it.
"""

from __future__ import annotations

from typing import Any

from .ledger import STATUS_COMING_TODAY, STATUS_ON_THE_WAY, Parcels

COUNTED = {STATUS_ON_THE_WAY, STATUS_COMING_TODAY}


def expected_parcels(parcels: Parcels) -> list[dict[str, Any]]:
    """The parcels that count as expected, most pressing first."""
    counted = [p for p in parcels.values() if p["status"] in COUNTED]
    return sorted(
        counted,
        key=lambda p: (
            p["status"] != STATUS_COMING_TODAY,
            p.get("by_date") or "9999-12-31",
            p.get("first_seen") or "",
        ),
    )
