"""Node: a "delivered" notice while nobody is home -> whether to say, and the words.

In:  whether nudges are on, the Notice, today, whether anyone is home
     (True / False / None when it can't tell), the parcel's status before
     the notice (or None); then the parcel as it was
     listed before the notice ended it, or None, and whether to hide the
     shop's name (a surprise, or might be one)
Out: delivered_away_due() -> True / False
     delivered_message() -> (title, message), e.g.
     ("Parcel delivered", "A parcel from Example Shop was delivered while
      everyone was out.")

Only when it is sure nobody is home: a delivery while someone is home says
nothing. Old emails read late don't set it off. A parcel that was waiting to
collect says nothing either: "delivered" then means someone picked it up.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from .ledger import STATUS_READY_TO_COLLECT
from .notice import DELIVERED, Notice

TITLE = "Parcel delivered"


def delivered_away_due(
    enabled: bool,
    notice: Notice,
    today: date,
    anyone_home: bool | None,
    status_before: str | None = None,
) -> bool:
    if not enabled or notice.kind != DELIVERED or anyone_home is not False:
        return False
    if status_before == STATUS_READY_TO_COLLECT:
        return False
    return notice.received is None or notice.received == today


def delivered_message(
    parcel: dict[str, Any] | None, notice: Notice, hide_name: bool
) -> tuple[str, str]:
    """Names the shop from the listed parcel, else the notice; never a surprise's."""
    who = None
    if not hide_name:
        who = (parcel or {}).get("sender_name") or notice.sender_name
    what = f"A parcel from {who}" if who else "A parcel"
    return TITLE, f"{what} was delivered while everyone was out."
