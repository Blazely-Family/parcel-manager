"""Node: should we nudge someone to open the gate now?

In:  the clock, the morning nudge time, whether the morning check has already
     run today, the expected parcels, whether the gate is closed, whether
     nudges are switched on, and (for a fresh notice) that notice
Out: True / False

Three moments can nudge:
- morning_check_due(): once a day, at the morning nudge time (or the first
  moment after it, e.g. after a restart). The pipeline marks the day as
  checked whether or not a nudge went out, so opening the gate at 8:10 and
  closing it at 9 doesn't set off a late "morning" nudge.
  nudge_for_morning() then says whether that check sends one.
- nudge_for_notice(): a notice that lands after the morning check and says
  the parcel is coming today (or is on the way and due by today). Before the
  morning check, the morning nudge covers it.

- gate_close_parcels(): the gate has just closed while a parcel is coming.
  Coming-today parcels count at any time; on-the-way parcels only between
  the morning nudge time and the "on its way until" time. A change from
  unknown/unavailable (e.g. a restart) is not a close, and there's at most
  one gate-close nudge per cooldown.

None nudges while the gate is open: there's nothing to do.
"""

from __future__ import annotations

from datetime import date, time
from typing import Any

from .ledger import STATUS_COMING_TODAY, STATUS_ON_THE_WAY
from .notice import COMING_TODAY, ON_THE_WAY, Notice

# Gate states that mean "we don't know", not "open".
_NOT_KNOWN = {None, "unknown", "unavailable"}


def morning_check_due(now: time, nudge_time: time, checked_today: bool) -> bool:
    """True once the morning nudge time has passed and today isn't checked yet."""
    return not checked_today and now >= nudge_time


def nudge_for_morning(
    enabled: bool, gate_closed: bool, expected: list[dict[str, Any]]
) -> bool:
    """True when the morning check should send a nudge."""
    return enabled and gate_closed and bool(expected)


def nudge_for_notice(
    enabled: bool,
    gate_closed: bool,
    checked_today: bool,
    notice: Notice,
    today: date,
) -> bool:
    """True when a fresh notice should nudge straight away."""
    if not (enabled and gate_closed and checked_today):
        return False
    if notice.received is not None and notice.received != today:
        return False  # an old email read late, e.g. after a restart
    if notice.kind == COMING_TODAY:
        return True
    return (
        notice.kind == ON_THE_WAY
        and notice.by_date is not None
        and notice.by_date <= today
    )


def gate_close_parcels(
    enabled: bool,
    old_state: str | None,
    new_state: str | None,
    expected: list[dict[str, Any]],
    now: time,
    nudge_time: time,
    on_the_way_until: time,
    minutes_since_last: float | None,
    cooldown_minutes: float,
) -> list[dict[str, Any]]:
    """The parcels to nudge about because the gate just closed (empty = no nudge)."""
    if not enabled or new_state != "closed":
        return []
    if old_state in _NOT_KNOWN or old_state == "closed":
        return []
    if minutes_since_last is not None and minutes_since_last < cooldown_minutes:
        return []
    on_way_hours = nudge_time <= now < on_the_way_until
    return [
        p
        for p in expected
        if p["status"] == STATUS_COMING_TODAY
        or (p["status"] == STATUS_ON_THE_WAY and on_way_hours)
    ]
