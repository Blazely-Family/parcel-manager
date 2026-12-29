"""Node: expected parcels -> the words of a nudge.

In:  the expected parcels (most pressing first) and the gate's name
Out: (title, message), e.g.
     ("Parcel expected", "A parcel from Example Shop is coming today. Front Gate is closed.")

The same message is sent to phones and spoken on panels, so it is short and
reads well aloud.
"""

from __future__ import annotations

from typing import Any

from .ledger import STATUS_COMING_TODAY

TITLE = "Parcel expected"


def _one(parcel: dict[str, Any]) -> str:
    who = parcel.get("sender_name")
    what = f"A parcel from {who}" if who else "A parcel"
    if parcel["status"] == STATUS_COMING_TODAY:
        return f"{what} is coming today."
    return f"{what} is on its way."


def nudge_message(expected: list[dict[str, Any]], gate_name: str) -> tuple[str, str]:
    """Return the title and message for a nudge."""
    count = len(expected)
    if count == 1:
        lead = _one(expected[0])
    else:
        today = sum(1 for p in expected if p["status"] == STATUS_COMING_TODAY)
        lead = f"{count} parcels are on their way"
        lead += f", {today} of them today." if today else "."
    return TITLE, f"{lead} {gate_name} is closed."
