"""Node: an email -> who the parcel is for, when the email makes it clear.

In:  the Email (its original recipient addresses and its text) and the
     people list from Configure (see parse_people)
Out: one person's name, or None when the email doesn't say or could be
     anyone's

Best effort, in this order (the first that names exactly one person wins):
1. A delivery name in the email: "Ship to:", "Deliver to", "Delivering to:",
   "Recipient:", "Shipping address" ... followed (within a line or two) by a
   listed name, or a courier subject like "notification - Sam Example
   SUBURB/...". This beats the mailbox: Alex can order a parcel for Sam.
2. The address the email was first sent to (email.to: the To, Delivered-To
   and forwarding headers, plus a "To:" line in a hand-forwarded email).
   A "+tag" is ignored, so name+shop@example.com is name@example.com.
3. A greeting: "Hi Sam", "Dear Sam". Last, because it's usually the buyer.
Only names and addresses listed in Configure count, and only when exactly
one person fits. A shared mailbox is simply left off the list, so mail sent
to it stays "unknown" instead of being guessed.

The people list is one person per line: "Name: address, other name, ...",
e.g. "Sam: sam@example.com, Samuel". Nothing about real people lives in the
code.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .notice import Email


@dataclass(frozen=True)
class Person:
    name: str  # as Luna should say it
    addresses: tuple[str, ...]  # lower case, no +tag
    names: tuple[str, ...]  # lower case: the name and any other names


_ADDRESS = re.compile(r"[\w.+'-]+@[\w-]+(?:\.[\w-]+)+")
_FORWARDED_TO = re.compile(r"^\s*To:\s*(.+)$", re.IGNORECASE | re.MULTILINE)
_GREETING = re.compile(r"\b(?:hi|hey|hello|dear)\s+([A-Za-z][A-Za-z'-]{1,30})", re.IGNORECASE)
# A label for who it's delivered to; the name comes in the next ~80 characters.
_DELIVERY_LABEL = re.compile(
    r"\b(?:ship(?:ping|ped)?\s+to|deliver(?:ing|ed|y)?\s+to|recipient(?:'s)?(?:\s+name)?|"
    r"shipping\s+address|delivery\s+address|addressed\s+to|attention|attn)\b:?(.{0,80})",
    re.IGNORECASE | re.DOTALL,
)
# Courier subjects that name the recipient, e.g. "notification - Sam Example SUBURB/123/OUT".
_SUBJECT_NAME = re.compile(r"notification\s*-\s*([^/]{2,60})/", re.IGNORECASE)


def plain_address(address: str) -> str:
    """Lower case, without a +tag: "Sam+Shop@Example.com" -> "sam@example.com"."""
    address = address.strip().strip("<>").lower()
    local, _, domain = address.partition("@")
    return f"{local.split('+', 1)[0]}@{domain}" if domain else address


def parse_people(text: str | None) -> list[Person]:
    """Configure's people list -> Person rows. Bad lines are skipped."""
    people = []
    for line in (text or "").splitlines():
        name, _, rest = line.partition(":")
        name = name.strip()
        if not name:
            continue
        parts = [p.strip() for p in rest.split(",") if p.strip()]
        addresses = tuple(plain_address(p) for p in parts if "@" in p)
        names = tuple(
            {name.lower(), *(p.lower() for p in parts if "@" not in p)}
        )
        people.append(Person(name=name[:40], addresses=addresses, names=names))
    return people


def _one(found: set[str]) -> str | None:
    return next(iter(found)) if len(found) == 1 else None


def by_address(addresses: list[str], people: list[Person]) -> str | None:
    """The one listed person these addresses belong to, if exactly one."""
    plain = {plain_address(a) for a in addresses}
    return _one({p.name for p in people if plain & set(p.addresses)})


def _named_in(text: str, people: list[Person]) -> set[str]:
    """Listed people whose name (or other name) appears as whole words in text."""
    low = text.lower()
    return {
        p.name
        for p in people
        if any(re.search(rf"(?<![a-z]){re.escape(n)}(?![a-z])", low) for n in p.names)
    }


def by_delivery_name(subject: str, text: str, people: list[Person]) -> str | None:
    """The one listed person named as who it's delivered to."""
    found: set[str] = set()
    for m in _DELIVERY_LABEL.finditer(text or ""):
        found |= _named_in(m.group(1), people)
    for m in _SUBJECT_NAME.finditer(subject or ""):
        found |= _named_in(m.group(1), people)
    return _one(found)


def by_greeting(text: str, people: list[Person]) -> str | None:
    """The one listed person the email greets (usually the buyer)."""
    said = {m.group(1).lower() for m in _GREETING.finditer(text or "")}
    return _one({p.name for p in people if said & set(p.names)})


def recipient(email: Email, people: list[Person]) -> str | None:
    """Who the parcel is for, from the email alone. None when unclear."""
    if not people:
        return None
    addresses = list(email.to)
    for line in _FORWARDED_TO.findall(email.text or ""):
        addresses += _ADDRESS.findall(line)
    return (
        by_delivery_name(email.subject, email.text, people)
        or by_address(addresses, people)
        or by_greeting(email.text, people)
    )
