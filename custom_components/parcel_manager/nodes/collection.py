"""Node: a "ready to collect" notice -> whether to tell people, and the words.

In:  whether nudges are on, the Notice, today; then the listed parcel(s)
     waiting (already masked when a surprise, see surprise.mask), today
Out: collection_alert_due() -> True / False
     collection_message() -> (title, message) for one parcel, e.g.
     ("Parcel ready to collect", "A parcel from Example Shop is ready to
      collect from Example Post Shop, by Friday 8 January.")

A parcel waiting at a pick-up point isn't coming to the door, so this has
nothing to do with the gate: it goes out whether the gate is open or shut,
and never offers to open it. Old emails read late (e.g. after a restart)
don't set it off.

missed_parcels() lists parcels whose delivery was missed but that aren't
ready to pick up yet (shown to voice, no alert of their own).

waiting_parcels() and reminder_message() are for the morning reminder:
every day at the morning nudge time while anything is waiting to be
collected, whatever the gate is doing.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from .ledger import STATUS_MISSED, STATUS_READY_TO_COLLECT, Parcels
from .notice import AWAITING_COLLECTION, Notice

TITLE = "Parcel ready to collect"


def collection_alert_due(enabled: bool, notice: Notice, today: date) -> bool:
    if not enabled or notice.kind != AWAITING_COLLECTION:
        return False
    return notice.received is None or notice.received == today


def _by(collect_by: str | None, today: date) -> str:
    if not collect_by:
        return ""
    day = date.fromisoformat(collect_by)
    if day < today:
        return f", which was due by {day.strftime('%A')} {day.day} {day.strftime('%B')}"
    if day == today:
        return ", by today"
    if day == today + timedelta(days=1):
        return ", by tomorrow"
    return f", by {day.strftime('%A')} {day.day} {day.strftime('%B')}"


def collection_message(parcel: dict[str, Any] | None, today: date) -> tuple[str, str]:
    parcel = parcel or {}
    who = parcel.get("sender_name")
    text = f"A parcel from {who}" if who else "A parcel"
    text += " is ready to collect"
    if parcel.get("collect_place"):
        text += f" from {parcel['collect_place']}"
    return TITLE, text + _by(parcel.get("collect_by"), today) + "."


def waiting_parcels(parcels: Parcels) -> list[dict[str, Any]]:
    """Parcels waiting to be collected, soonest "collect by" first."""
    waiting = [p for p in parcels.values() if p["status"] == STATUS_READY_TO_COLLECT]
    return sorted(waiting, key=lambda p: p.get("collect_by") or "9999-12-31")


def reminder_message(waiting: list[dict[str, Any]], today: date) -> tuple[str, str]:
    """The morning reminder: one parcel in full, or how many are waiting."""
    if len(waiting) == 1:
        return TITLE, collection_message(waiting[0], today)[1]
    return TITLE, f"{len(waiting)} parcels are waiting to be collected."


def missed_parcels(parcels: Parcels) -> list[dict[str, Any]]:
    """Parcels whose delivery was missed and aren't ready to pick up yet."""
    return [p for p in parcels.values() if p["status"] == STATUS_MISSED]
