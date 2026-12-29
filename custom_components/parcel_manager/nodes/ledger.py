"""Node: the parcel list, updated by notices and by the passing days.

In:  the current parcel list (dict of key -> parcel dict), a Notice, today
Out: a new parcel list (the input is never changed)

A parcel is a plain dict so it can be saved as-is:
    key, carrier, sender_name, tracking, status, by_date, coming_today_on,
    on_the_way_since, contents, first_seen, last_notice
Dates are ISO strings ("2027-01-04") so the list survives a restart.

Rules
- Matching a notice to a listed parcel: see find_parcel().
- Label created / on the way / coming today / exception add the parcel or
  move it along. A later "on the way" never undoes "coming today" on the
  same day.
- Delivered, attempted delivery and awaiting collection end it: the parcel
  isn't coming to the door any more, so it leaves the list.
- Returns and unknown notices change nothing.
- age_out(): "coming today" only lasts for that day, and a parcel nobody has
  heard about for a while is forgotten (see forget_after_days), so a lost
  "delivered" email can't nudge forever.
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Any

from .notice import (
    ATTEMPTED,
    AWAITING_COLLECTION,
    COMING_TODAY,
    DELIVERED,
    EXCEPTION,
    LABEL_CREATED,
    ON_THE_WAY,
    Notice,
)

# Parcel statuses kept in the list.
STATUS_LABEL_CREATED = "label_created"
STATUS_ON_THE_WAY = "on_the_way"
STATUS_COMING_TODAY = "coming_today"
STATUSES = [STATUS_LABEL_CREATED, STATUS_ON_THE_WAY, STATUS_COMING_TODAY]

_ENDS = {DELIVERED, ATTEMPTED, AWAITING_COLLECTION}
_RANK = {STATUS_LABEL_CREATED: 0, STATUS_ON_THE_WAY: 1, STATUS_COMING_TODAY: 2}

Parcels = dict[str, dict[str, Any]]


def parcel_key(notice: Notice) -> str:
    """One key per parcel: the tracking number, else carrier + sender.

    The tracking number alone (not carrier + number) so a shop's "shipped"
    email and the carrier's own notices for the same parcel land on one entry.
    """
    if notice.tracking:
        return f"track:{notice.tracking}"
    return f"from:{notice.carrier}|{(notice.sender_name or '?').lower()}"


def same_name(a: str | None, b: str | None) -> bool:
    """Loose name match: "Example Shop" == "exampleshop" == "Example-Shop"."""
    norm = lambda t: re.sub(r"[^a-z0-9]", "", (t or "").lower())
    return bool(norm(a)) and norm(a) == norm(b)


def find_parcel(parcels: Parcels, notice: Notice) -> str | None:
    """The key of the listed parcel this notice is about, or None for a new one.

    In order:
    1. same_as: the shop email reader already matched it to a listed parcel.
    2. The same tracking number, from any carrier or shop.
    3. The same sender name, when one side has no tracking number, so a
       "delivered" email that leaves the number out still ends the right
       parcel, and a shop email without a number doesn't add a second one.
    """
    if notice.same_as and notice.same_as in parcels:
        return notice.same_as
    if notice.tracking:
        for k, p in parcels.items():
            if p.get("tracking") == notice.tracking:
                return k
    if notice.sender_name:
        for k, p in parcels.items():
            if (notice.tracking is None or p.get("tracking") is None) and same_name(
                p.get("sender_name"), notice.sender_name
            ):
                return k
    return None


def apply_notice(parcels: Parcels, notice: Notice, today: date) -> Parcels:
    """Return the parcel list after this notice."""
    out = {k: dict(v) for k, v in parcels.items()}
    key = find_parcel(out, notice)

    if notice.kind in _ENDS:
        if key is not None:
            del out[key]
        return out

    if notice.kind == LABEL_CREATED:
        status = STATUS_LABEL_CREATED
    elif notice.kind == ON_THE_WAY:
        status = STATUS_ON_THE_WAY
    elif notice.kind == COMING_TODAY:
        status = STATUS_COMING_TODAY
    elif notice.kind == EXCEPTION:
        status = None  # still coming; keep whatever status it had
    else:
        return out  # returns and unknown notices change nothing

    if key is None:
        key = parcel_key(notice)
        out[key] = {
            "key": key,
            "carrier": notice.carrier,
            "sender_name": notice.sender_name,
            "tracking": notice.tracking,
            "status": status or STATUS_ON_THE_WAY,
            "by_date": None,
            "coming_today_on": None,
            "on_the_way_since": None,
            "contents": [],
            "first_seen": today.isoformat(),
            "last_notice": today.isoformat(),
        }
    parcel = out[key]
    if status is not None and _RANK[status] >= _RANK.get(parcel["status"], 0):
        parcel["status"] = status
    elif status == STATUS_ON_THE_WAY and parcel["status"] == STATUS_COMING_TODAY:
        if parcel.get("coming_today_on") != today.isoformat():
            parcel["status"] = STATUS_ON_THE_WAY
    if notice.kind == COMING_TODAY:
        parcel["coming_today_on"] = today.isoformat()
    if notice.kind == ON_THE_WAY and not parcel.get("on_the_way_since"):
        parcel["on_the_way_since"] = today.isoformat()
    if notice.by_date is not None:
        parcel["by_date"] = notice.by_date.isoformat()
    if notice.sender_name and not parcel.get("sender_name"):
        parcel["sender_name"] = notice.sender_name
    if notice.contents and not parcel.get("contents"):
        parcel["contents"] = list(notice.contents)  # a later email never wipes them
    if notice.tracking and not parcel.get("tracking"):
        parcel["tracking"] = notice.tracking
    parcel["last_notice"] = today.isoformat()
    return out


def age_out(parcels: Parcels, today: date, forget_after_days: int) -> Parcels:
    """Return the list with yesterday's "coming today" undone and stale parcels gone.

    forget_after_days counts from the parcel's "expected by" date, or from its
    last notice when it has no date. 0 means never forget.
    """
    out: Parcels = {}
    for key, parcel in parcels.items():
        p = dict(parcel)
        if (
            p["status"] == STATUS_COMING_TODAY
            and p.get("coming_today_on") != today.isoformat()
        ):
            p["status"] = STATUS_ON_THE_WAY
        if forget_after_days > 0:
            since = p.get("by_date") or p.get("last_notice") or p.get("first_seen")
            if since and today > date.fromisoformat(since) + timedelta(
                days=forget_after_days
            ):
                continue
        out[key] = p
    return out
