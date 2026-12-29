"""Node: expected parcels -> a short spoken answer, e.g. for a voice assistant.

In:  the expected parcels (most pressing first) and today
Out: one or two plain sentences, e.g.
     "Coming today: a parcel from Example Shop. Also on its way: a parcel
      from Sample Store, due by Friday 8 January."

Answers both "anything coming today?" and "when's my next parcel?", and
ends with any parcels waiting to be collected (and where), when given. Who
it's for is said when known: "for Sam" when a person said so, "addressed to
Sam" when only the email suggested it (surprises are masked before this, so
they never say). When a
shop email listed the items, they're named too: "a parcel from Example Shop
(Blue mug and Tea towel)". Nudges use nodes/message.py and never name them. The
carrier's date is a latest date ("by"), so it is always said as "due by",
never as the day it will come.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from .ledger import STATUS_COMING_TODAY


def _when(by: str | None, today: date) -> str:
    if not by:
        return ""
    day = date.fromisoformat(by)
    if day < today:
        return ", overdue"
    if day == today:
        return ", due by today"
    if day == today + timedelta(days=1):
        return ", due by tomorrow"
    return f", due by {day.strftime('%A')} {day.day} {day.strftime('%B')}"


def _for(p: dict[str, Any]) -> str:
    """ "for Sam" when someone said so; "addressed to Sam" when only an email
    suggested it (that's often just who ordered it)."""
    name = p.get("for")
    if not name:
        return ""
    return f" for {name}" if p.get("for_source") == "told" else f" addressed to {name}"


def _parcel(p: dict[str, Any], today: date, with_date: bool) -> str:
    who = p.get("sender_name")
    text = "a parcel" + _for(p) + (f" from {who}" if who else "")
    if p.get("contents"):
        text += f" ({_join(list(p['contents']))})"
    return text + (_when(p.get("by_date"), today) if with_date else "")


def _join(items: list[str]) -> str:
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def _waiting(p: dict[str, Any], today: date) -> str:
    text = _parcel(p, today, False)
    if p.get("collect_place"):
        text += f" at {p['collect_place']}"
    return text


def spoken_answer(
    expected: list[dict[str, Any]],
    today: date,
    waiting: list[dict[str, Any]] | None = None,
    missed: list[dict[str, Any]] | None = None,
) -> str:
    """Say what's coming today, what else is on its way, and what's waiting."""
    pickup = ""
    if missed:
        pickup += (
            " Missed delivery, not ready to pick up yet: "
            + _join([_parcel(p, today, False) for p in missed])
            + "."
        )
    if waiting:
        pickup += (
            " Waiting to be collected: "
            + _join([_waiting(p, today) for p in waiting])
            + "."
        )
    if not expected:
        return "No parcels are on their way." + pickup
    coming = [p for p in expected if p["status"] == STATUS_COMING_TODAY]
    later = [p for p in expected if p["status"] != STATUS_COMING_TODAY]
    parts = []
    if coming:
        parts.append("Coming today: " + _join([_parcel(p, today, False) for p in coming]) + ".")
    else:
        parts.append("Nothing is marked as coming today.")
    if later:
        lead = "Also on its way: " if coming else "On its way: "
        parts.append(lead + _join([_parcel(p, today, True) for p in later]) + ".")
    return " ".join(parts) + pickup
