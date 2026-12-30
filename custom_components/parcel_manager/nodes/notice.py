"""Node data: the shapes passed between the parcel nodes.

In:  nothing (definitions only)
Out: Email (what arrived in the mailbox), Notice (what a carrier reader made
     of it) and the notice kinds

A Notice is carrier-neutral: once a carrier reader (or the shop email reader)
has turned an email into a Notice, nothing downstream needs to know who sent
it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

# Notice kinds, in the order a parcel usually goes through them.
LABEL_CREATED = "label_created"  # sender has made a label; nothing shipped yet
ON_THE_WAY = "on_the_way"  # carrier has the parcel
COMING_TODAY = "coming_today"  # out for delivery today
DELIVERED = "delivered"
ATTEMPTED = "attempted"  # driver couldn't deliver
AWAITING_COLLECTION = "awaiting_collection"  # waiting at a pick-up point
EXCEPTION = "exception"  # delay or other problem; still coming
RETURN = "return"  # a parcel going back to a sender, not one coming here
UNKNOWN = "unknown"  # from a carrier, but not a kind we recognise

KINDS = [
    LABEL_CREATED,
    ON_THE_WAY,
    COMING_TODAY,
    DELIVERED,
    ATTEMPTED,
    AWAITING_COLLECTION,
    EXCEPTION,
    RETURN,
    UNKNOWN,
]


@dataclass(frozen=True)
class Email:
    """One message from the mailbox, as plain text."""

    sender: str  # the From address
    subject: str
    text: str  # body as plain text (HTML already stripped)
    received: date | None  # the day it was sent, when the email says
    to: tuple[str, ...] = ()  # addresses it was first sent to (before forwarding)


@dataclass(frozen=True)
class Notice:
    """One delivery notice, whatever carrier it came from."""

    carrier: str  # e.g. "Australia Post"
    kind: str  # one of KINDS
    sender_name: str | None  # who the parcel is from, e.g. a shop
    tracking: str | None  # tracking number, when the email has one
    by_date: date | None  # "expected by" date, when the email has one
    received: date | None  # the day the notice was sent
    same_as: str | None = None  # key of a listed parcel this is about, if known
    contents: tuple[str, ...] = ()  # item names, when a shop email lists them
    collect_place: str | None = None  # where to pick it up (awaiting collection)
    collect_by: date | None = None  # last day to pick it up, when the email says
    order: str | None = None  # the shop's order number, when the email has one
    recipient: str | None = None  # who it's for, when the email makes it clear (nodes/recipient.py)
