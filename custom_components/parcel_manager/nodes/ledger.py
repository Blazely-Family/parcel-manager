"""Node: the parcel list, updated by notices and by the passing days.

In:  the current parcel list (dict of key -> parcel dict), a Notice, today
Out: a new parcel list (the input is never changed)

A parcel is a plain dict so it can be saved as-is:
    key, carrier, sender_name, tracking, status, by_date, coming_today_on,
    on_the_way_since, contents, collect_place, collect_by, first_seen,
    last_notice, orders (shop order numbers), other_tracking (more numbers
    for the same parcel, e.g. a shop's and the carrier's), for + for_source
    (who it's for: "email" when an email suggested it, "told" when a person
    said; told always wins)
Dates are ISO strings ("2027-01-04") so the list survives a restart.

Rules
- Matching a notice to a listed parcel: see match.find_parcel().
- Label created / on the way / coming today / exception add the parcel or
  move it along. A later "on the way" never undoes "coming today" on the
  same day.
- Delivered ends it: it leaves the list.
- Attempted delivery ("we missed you") keeps it as missed: not coming to the
  door, not ready to pick up yet. A later "ready to collect" or "coming
  today" (another attempt) moves it on.
- Awaiting collection keeps it as ready_to_collect (with collect_place and
  collect_by when known) until a "delivered" notice says it was picked up.
  It no longer counts as coming to the door (see expected.py).
- Returns and unknown notices change nothing.
- age_out(): "coming today" only lasts for that day, and a parcel nobody has
  heard about for a while is forgotten (see forget_after_days), so a lost
  "delivered" email can't nudge forever. Missed and ready-to-collect parcels
  are kept.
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
from .match import find_parcel, item_fits, same_name

# Parcel statuses kept in the list.
STATUS_LABEL_CREATED = "label_created"
STATUS_ON_THE_WAY = "on_the_way"
STATUS_COMING_TODAY = "coming_today"
STATUS_MISSED = "missed"  # delivery attempted, not ready to pick up yet
STATUS_READY_TO_COLLECT = "ready_to_collect"  # waiting at a pick-up point
STATUSES = [
    STATUS_LABEL_CREATED,
    STATUS_ON_THE_WAY,
    STATUS_MISSED,
    STATUS_COMING_TODAY,
    STATUS_READY_TO_COLLECT,
]
# Parcels kept until someone collects them or a "delivered" notice comes:
# age_out never forgets these.
HELD = {STATUS_MISSED, STATUS_READY_TO_COLLECT}

_ENDS = {DELIVERED}
# A notice only moves a parcel forward, except "missed", which always wins
# over "coming today". "Missed" ranks below "coming today" so a second
# delivery attempt ("coming today" again) still moves it on.
_RANK = {
    STATUS_LABEL_CREATED: 0,
    STATUS_ON_THE_WAY: 1,
    STATUS_MISSED: 2,
    STATUS_COMING_TODAY: 3,
    STATUS_READY_TO_COLLECT: 4,
}

Parcels = dict[str, dict[str, Any]]



def parcel_key(notice: Notice) -> str:
    """One key per parcel: the tracking number, else carrier + sender.

    The tracking number alone (not carrier + number) so a shop's "shipped"
    email and the carrier's own notices for the same parcel land on one entry.
    """
    if notice.tracking:
        return f"track:{notice.tracking}"
    if notice.order:
        item = (notice.contents or ("",))[0].lower()[:40]
        return f"order:{notice.order}|{item}"
    item = (notice.contents or ("",))[0].lower()[:40]
    return f"from:{notice.carrier}|{(notice.sender_name or '?').lower()}|{item}"


def tracking_tail(text: str | None) -> str:
    """Letters and digits only, upper case: for "ends in ..." matching."""
    return re.sub(r"[^A-Z0-9]", "", (text or "").upper())


def fits(
    parcel: dict[str, Any],
    shop: str | None,
    tracking_end: str | None,
    item: str | None = None,
) -> bool:
    """Does what someone said ("from X", "ending in 1234", "the Bunny vs
    Monkey one") fit this parcel?

    Any part may be missing, not all. The shop matches loosely (same_name);
    tracking_end must be the end of the tracking number; the item must fit
    one of the parcel's items (match.item_fits: either may be cut short).
    """
    end = tracking_tail(tracking_end)
    if not shop and not end and not item:
        return False
    if shop and not same_name(parcel.get("sender_name"), shop):
        return False
    if item and not item_fits(item, parcel.get("contents") or []):
        return False
    return not end or tracking_tail(parcel.get("tracking")).endswith(end)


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
    elif notice.kind == AWAITING_COLLECTION:
        status = STATUS_READY_TO_COLLECT
    elif notice.kind == ATTEMPTED:
        status = STATUS_MISSED
    elif notice.kind == EXCEPTION:
        status = None  # still coming; keep whatever status it had
    else:
        return out  # returns and unknown notices change nothing

    if key is None:
        key = parcel_key(notice)
        n = 2
        while key in out:  # two parcels can't share a key
            key = f"{parcel_key(notice)}#{n}"
            n += 1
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
    missed_now = (
        status == STATUS_MISSED and parcel["status"] != STATUS_READY_TO_COLLECT
    )  # a missed attempt beats "coming today", never "ready to collect"
    if status is not None and (
        missed_now or _RANK[status] >= _RANK.get(parcel["status"], 0)
    ):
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
    if notice.collect_place:
        parcel["collect_place"] = notice.collect_place
    if notice.collect_by is not None:
        parcel["collect_by"] = notice.collect_by.isoformat()
    if notice.contents and not parcel.get("contents"):
        parcel["contents"] = list(notice.contents)  # a later email never wipes them
    if notice.tracking and not parcel.get("tracking"):
        parcel["tracking"] = notice.tracking
    elif notice.tracking and notice.tracking != parcel.get("tracking"):
        others = parcel.setdefault("other_tracking", [])
        if notice.tracking not in others:
            others.append(notice.tracking)
    if notice.recipient and parcel.get("for_source") != "told":
        parcel["for"], parcel["for_source"] = notice.recipient, "email"
    if notice.order and notice.order not in (parcel.get("orders") or []):
        parcel["orders"] = [*(parcel.get("orders") or []), notice.order]
    if notice.contents and parcel.get("contents"):
        extra = [i for i in notice.contents if not item_fits(i, parcel["contents"])]
        parcel["contents"] = [*parcel["contents"], *extra][:5]
    parcel["last_notice"] = today.isoformat()
    return out


def age_out(parcels: Parcels, today: date, forget_after_days: int) -> Parcels:
    """Return the list with yesterday's "coming today" undone and stale parcels gone.

    forget_after_days counts from the parcel's "expected by" date, else its
    last notice. 0 means never forget. A missed or waiting-to-be-collected
    parcel (HELD) is never forgotten: it keeps its morning reminder until someone says it was
    picked up (collected.mark_collected) or a "delivered" notice comes.
    """
    out: Parcels = {}
    for key, parcel in parcels.items():
        p = dict(parcel)
        if (
            p["status"] == STATUS_COMING_TODAY
            and p.get("coming_today_on") != today.isoformat()
        ):
            p["status"] = STATUS_ON_THE_WAY
        if forget_after_days > 0 and p["status"] not in HELD:
            since = (
                p.get("by_date")
                or p.get("last_notice")
                or p.get("first_seen")
            )
            if since and today > date.fromisoformat(since) + timedelta(
                days=forget_after_days
            ):
                continue
        out[key] = p
    return out
