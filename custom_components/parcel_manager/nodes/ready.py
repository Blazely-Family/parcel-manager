"""Node: expected parcels -> the ones worth nudging about today.

In:  the expected parcels (from expected.expected_parcels), today,
     wait_days (the "Wait after on its way" setting)
Out: the same parcels, filtered, in the same order

- "Coming today" (incl. out for delivery) always counts.
- "On its way" only counts from wait_days after the parcel went on its way:
  a first scan says little about the day, and nothing gets here sooner.
  Parcels saved before this rule existed use their first-seen date.
- Overdue: a parcel that was "coming today" on an earlier day and didn't
  turn up (now back to "on its way") skips the wait: the next day is a
  likely day for it.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from .ledger import STATUS_COMING_TODAY, STATUS_ON_THE_WAY


def ready_today(
    expected: list[dict[str, Any]], today: date, wait_days: int
) -> list[dict[str, Any]]:
    """The expected parcels to nudge about today."""
    out = []
    for p in expected:
        if p["status"] == STATUS_COMING_TODAY:
            out.append(p)
        elif p["status"] == STATUS_ON_THE_WAY and p.get("coming_today_on"):
            out.append(p)  # overdue: was due on an earlier day
        elif p["status"] == STATUS_ON_THE_WAY:
            since = p.get("on_the_way_since") or p.get("first_seen")
            if since and date.fromisoformat(since) + timedelta(days=wait_days) <= today:
                out.append(p)
    return out
