"""Node: the "Open for delivery" button id on phone notifications.

In:  a date (making one) or an action id + today (checking one)
Out: the action id, or whether a tapped id should open the gate

The id carries the day the nudge was sent, so tapping an old notification
from earlier in the week does nothing. Only today's nudge opens the gate.
"""

from __future__ import annotations

from datetime import date

PREFIX = "PARCEL_MANAGER_OPEN_GATE_"


def action_id(day: date) -> str:
    """The action id for a nudge sent on this day."""
    return f"{PREFIX}{day.strftime('%Y%m%d')}"


def opens_gate(action: str | None, today: date) -> bool:
    """True when a tapped action is today's "Open for delivery"."""
    return action == action_id(today)
