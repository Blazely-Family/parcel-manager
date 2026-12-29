"""Node: an order number and a quoted item name, read straight from the email.

In:  the Email
Out: order_in_email() -> the order number, e.g. "123-1234567-1234567", or None
     item_in_subject() -> a quoted item name from the subject, e.g.
     "Bunny vs Monkey" from "Delivered: 'Bunny vs Monkey...' and 1 more item",
     or None

A backstop for the shop email reader: the model often leaves these out, and
they are what keeps two parcels from the same shop apart (see match.py).
Plain patterns only, so nothing is made up.
"""

from __future__ import annotations

import re

from ..notice import Email

_ORDER = re.compile(
    r"\border\s*(?:number|no\.?|#)?\s*[:#]?\s*#?\s*([A-Z0-9]{2,}(?:-[A-Z0-9]+)*)", re.I
)
_QUOTED = re.compile(r"['\u2018\u2019\"\u201c\u201d]([^'\u2018\u2019\"\u201c\u201d]{4,80})['\u2018\u2019\"\u201c\u201d]")


def order_in_email(email: Email) -> str | None:
    for text in (email.subject, email.text):
        for found in _ORDER.finditer(text or ""):
            number = found.group(1).upper()
            if 6 <= len(number) <= 40 and re.search(r"\d", number):
                return number
    return None


def item_in_subject(email: Email) -> str | None:
    found = _QUOTED.search(email.subject or "")
    if not found:
        return None
    item = found.group(1).replace("...", "").replace("\u2026", "").strip(" .")
    return item or None
