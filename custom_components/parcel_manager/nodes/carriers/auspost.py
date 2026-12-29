"""Carrier reader: Australia Post delivery notification emails.

In:  an Email
Out: a Notice, or None when the email isn't from Australia Post

How it reads them:
- Sender: any address at auspost.com.au (notices come from a
  notifications.auspost.com.au address).
- Kind: from phrases in the subject, falling back to the body. Return notices
  ("being returned", "has been returned") are checked first so they are never
  mistaken for an incoming parcel.
- Who it's from: "Your parcel from <sender> is on its way" style subjects.
- Tracking number and "Expected delivery: By <weekday> <d Mon yyyy>" from the
  body, when present.
- Ready to collect: where to collect it ("Collect from: ...") and the last
  day ("Collect by ..."), when present. Both are optional: the wording is
  matched loosely and checked against the first real email.
- "Ready to collect" is checked before "attempted delivery", so a "we missed
  you, it's ready to collect" email counts as ready to collect.

Australia Post's notice types are listed in its "Tracking notifications for
Parcel Post and Express Post" guide. Phrases here are matched loosely, so a
small wording change by Australia Post still reads correctly.
"""

from __future__ import annotations

import re
from datetime import date, datetime

from ..notice import (
    ATTEMPTED,
    AWAITING_COLLECTION,
    COMING_TODAY,
    DELIVERED,
    EXCEPTION,
    LABEL_CREATED,
    ON_THE_WAY,
    RETURN,
    UNKNOWN,
    Email,
    Notice,
)

CARRIER = "Australia Post"

_SENDER = re.compile(r"@([a-z0-9-]+\.)*auspost\.com\.au\s*>?\s*$", re.I)

# (kind, phrases). First match wins, so order matters: returns before
# delivered ("has been returned" vs "delivered"), and the more specific
# delivery phrases before "on its way".
_KIND_PHRASES: list[tuple[str, tuple[str, ...]]] = [
    (RETURN, ("being returned", "has been returned", "returned to", "return to sender")),
    (AWAITING_COLLECTION, ("ready to collect", "ready for collection",
                           "awaiting collection", "ready for pick up",
                           "ready for pickup")),
    (ATTEMPTED, ("attempted", "couldn't deliver", "could not deliver",
                 "unable to deliver", "we missed you", "card left")),
    (DELIVERED, ("has been delivered", "was delivered", "is delivered", "delivered",
                 "has been collected", "was collected", "you collected",
                 "you've collected", "you have collected", "you picked up",
                 "you've picked up", "you have picked up")),
    (COMING_TODAY, ("coming today", "arriving today", "out for delivery",
                    "delivery today", "will be delivered today")),
    (ON_THE_WAY, ("on its way", "on the way", "is coming")),
    (LABEL_CREATED, ("label created", "label has been created",
                     "getting ready", "being prepared", "preparing your")),
    (EXCEPTION, ("delay", "delayed", "exception", "running late",
                 "can't be delivered", "cannot be delivered")),
]

_FROM_NAME = re.compile(
    r"\b(?:parcel|delivery|item|order)\s+from\s+(.+?)\s+"
    r"(?:is|has|was|will|are|have|couldn't|could|can't|can)\b",
    re.I,
)
_TRACKING = re.compile(
    r"(?:tracking|parcel|consignment|article)\s*(?:number|no\.?|id|#)\s*[:\-]?\s*"
    r"([A-Z0-9]{8,30})\b",
    re.I,
)
_BY_DATE = re.compile(
    r"(?:expected|estimated)\s+delivery\s*[:\-]?\s*(?:by\s+)?"
    r"(?:(?:mon|tue|wed|thu|fri|sat|sun)[a-z]*,?\s+)?"
    r"(\d{1,2})(?:st|nd|rd|th)?\s+([a-z]{3,9})\.?,?\s+(\d{4})",
    re.I,
)


# The "Collect from: ..." label in AusPost's emails; tried first, because
# "Awaiting collection From <shop>" also fits the looser pattern below.
_COLLECT_FROM_LABEL = re.compile(r"collect\s+(?:from|at)\s*:\s*([^\n]{3,80})", re.I)
_COLLECT_PLACE = re.compile(
    r"(?:collect(?:ion)?\s*(?:it\s+)?(?:from|at|point|location)|pick\s*(?:it\s+)?up\s+(?:from|at))"
    r"\s*[:\-]?\s*([^\n]{3,80})",
    re.I,
)
_COLLECT_BY = re.compile(
    r"(?:collect(?:ed)?\s+(?:it\s+)?(?:by|before)|pick\s*(?:it\s+)?up\s+(?:by|before)|available\s+until|held\s+until)"
    r"\s*[:\-]?\s*(?:(?:mon|tue|wed|thu|fri|sat|sun)[a-z]*,?\s+)?"
    r"(\d{1,2})(?:st|nd|rd|th)?\s+([a-z]{3,9})\.?,?(?:\s+(\d{4}))?",
    re.I,
)
_PLAIN_PLACE = re.compile(r"^[A-Za-z0-9 .,\-'&/()]+$")


def is_from_auspost(sender: str) -> bool:
    """True when the From address is an Australia Post one."""
    return bool(_SENDER.search(sender or ""))


def kind_of(subject: str, text: str) -> str:
    """The notice kind, from the subject first and then the body."""
    for haystack in (subject, text):
        lowered = (haystack or "").lower()
        for kind, phrases in _KIND_PHRASES:
            if any(p in lowered for p in phrases):
                return kind
    return UNKNOWN


def sender_name(subject: str, text: str) -> str | None:
    """Who the parcel is from, e.g. a shop name, when the email says."""
    for haystack in (subject, text):
        match = _FROM_NAME.search(haystack or "")
        if match:
            return match.group(1).strip(" .,:")
    return None


def tracking_number(text: str) -> str | None:
    match = _TRACKING.search(text or "")
    return match.group(1).upper() if match else None


def by_date(text: str) -> date | None:
    """The "expected delivery by" date, when the email has one."""
    match = _BY_DATE.search(text or "")
    if not match:
        return None
    day, month, year = match.groups()
    try:
        return datetime.strptime(f"{day} {month[:3].title()} {year}", "%d %b %Y").date()
    except ValueError:
        return None


def collect_place(text: str) -> str | None:
    """Where to collect it, e.g. "Example Post Shop", kept short and plain.

    It is spoken on panels, so anything that isn't a plain place name is
    dropped rather than read out.
    """
    match = _COLLECT_FROM_LABEL.search(text or "") or _COLLECT_PLACE.search(text or "")
    if not match:
        return None
    place = re.split(
        r"\s+(?:collect|pick\s*up|by|before|until)\b", match.group(1), maxsplit=1, flags=re.I
    )[0]
    place = " ".join(place.split()).strip(" .,:-")[:60].strip()
    return place if place and _PLAIN_PLACE.match(place) else None


def collect_by(text: str, received: date | None) -> date | None:
    """The last day to collect it. A date without a year is the next one."""
    match = _COLLECT_BY.search(text or "")
    if not match:
        return None
    day, month, year = match.groups()
    base = received or date.today()
    try:
        found = datetime.strptime(
            f"{day} {month[:3].title()} {year or base.year}", "%d %b %Y"
        ).date()
    except ValueError:
        return None
    if not year and found < base:
        found = found.replace(year=base.year + 1)
    return found


def read(email: Email) -> Notice | None:
    """Read an Australia Post email, or return None for anyone else's."""
    if not is_from_auspost(email.sender):
        return None
    kind = kind_of(email.subject, email.text)
    collecting = kind == AWAITING_COLLECTION
    return Notice(
        carrier=CARRIER,
        kind=kind,
        sender_name=sender_name(email.subject, email.text),
        tracking=tracking_number(email.text),
        by_date=by_date(email.text),
        received=email.received,
        collect_place=collect_place(email.text) if collecting else None,
        collect_by=collect_by(email.text, email.received) if collecting else None,
    )
