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
    (ATTEMPTED, ("attempted", "couldn't deliver", "could not deliver",
                 "unable to deliver", "we missed you", "card left")),
    (AWAITING_COLLECTION, ("ready to collect", "ready for collection",
                           "awaiting collection", "ready for pick up",
                           "ready for pickup")),
    (DELIVERED, ("has been delivered", "was delivered", "is delivered", "delivered")),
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


def read(email: Email) -> Notice | None:
    """Read an Australia Post email, or return None for anyone else's."""
    if not is_from_auspost(email.sender):
        return None
    return Notice(
        carrier=CARRIER,
        kind=kind_of(email.subject, email.text),
        sender_name=sender_name(email.subject, email.text),
        tracking=tracking_number(email.text),
        by_date=by_date(email.text),
        received=email.received,
    )
