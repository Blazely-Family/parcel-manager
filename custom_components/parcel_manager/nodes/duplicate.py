"""Node: is this notice a repeat, or about a parcel that's already been delivered?

In:  the Notice, today, the recent-notice list and the delivered list
     (both saved; lists of [key, ISO date])
Out: check() -> None (go ahead), REPEAT or ALREADY_DELIVERED
     remember() -> the two lists after this notice

The same AusPost notice can arrive twice (AusPost's own copy, and one
forwarded from someone's mailbox). The second copy changes nothing and
sends no alert.

- REPEAT: same kind of notice for the same parcel (tracking number, else
  sender) sent the same day, seen in the last few days.
- ALREADY_DELIVERED: a notice other than "delivered" for a tracking number
  that was delivered in the last DELIVERED_DAYS days, e.g. a late "on its
  way" copy, so a delivered parcel can't come back on the list.
  Only by tracking number: two parcels from one shop are told apart that way.
"""

from __future__ import annotations

from datetime import date, timedelta

from .notice import DELIVERED, Notice

REPEAT = "repeat"
ALREADY_DELIVERED = "already_delivered"

RECENT_DAYS = 3
DELIVERED_DAYS = 14

Seen = list[list[str]]  # [[key, "2027-01-04"], ...]


def _who(notice: Notice) -> str:
    """Which parcel: tracking number, else order number, else shop + first item.

    So two parcels from one shop on the same day (no tracking numbers) are
    not mistaken for copies of one notice.
    """
    if notice.tracking:
        return notice.tracking
    item = (notice.contents or ("",))[0].lower()[:40]
    if notice.order:
        return f"order:{notice.order}|{item}"
    return f"from:{(notice.sender_name or '?').lower()}|{item}"


def notice_key(notice: Notice, today: date) -> str:
    sent = (notice.received or today).isoformat()
    # No carrier: a copy read by the shop email reader matches the carrier's own.
    return f"{notice.kind}|{_who(notice)}|{sent}"


def check(notice: Notice, today: date, recent: Seen, delivered: Seen) -> str | None:
    if notice_key(notice, today) in {k for k, _ in recent}:
        return REPEAT
    if (
        notice.kind != DELIVERED
        and notice.tracking
        and notice.tracking in {k for k, _ in delivered}
    ):
        return ALREADY_DELIVERED
    return None


def _keep(seen: Seen, today: date, days: int) -> Seen:
    oldest = today - timedelta(days=days)
    return [[k, d] for k, d in seen if date.fromisoformat(d) >= oldest]


def remember(
    notice: Notice, today: date, recent: Seen, delivered: Seen
) -> tuple[Seen, Seen]:
    recent = _keep(recent, today, RECENT_DAYS) + [[notice_key(notice, today), today.isoformat()]]
    delivered = _keep(delivered, today, DELIVERED_DAYS)
    if notice.kind == DELIVERED and notice.tracking:
        delivered.append([notice.tracking, today.isoformat()])
    return recent, delivered
