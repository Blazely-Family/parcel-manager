"""Node: the AI model's "contents" answer -> a short, safe list of items.

In:  the model's contents answer (untrusted text), the Email
Out: a tuple of up to MAX_ITEMS plain item names, e.g. ("Black filament",
     "Nozzle kit"); empty when the email doesn't list any

The items end up with a voice assistant that can control the house, and
they come from an email anyone could send. So only plain, short names that
the email itself contains get through:
- split on commas, semicolons and new lines;
- letters, digits, spaces and . , - ' & / + ( ) x only (anything else drops
  the item);
- at most MAX_ITEM_CHARS characters and MAX_ITEMS items;
- every word of 3+ letters must appear in the email, so nothing is made up.
"""

from __future__ import annotations

import re
from typing import Any

from ..notice import Email

MAX_ITEMS = 5
MAX_ITEM_CHARS = 40
_PLAIN = re.compile(r"^[A-Za-z0-9 .,\-'&/+()]+$")
_WORD = re.compile(r"[A-Za-z]{3,}")


def clean_contents(value: Any, email: Email) -> tuple[str, ...]:
    if not isinstance(value, str):
        return ()
    haystack = f"{email.subject}\n{email.text}".lower()
    items: list[str] = []
    for raw in re.split(r"[,;\n]", value):
        item = " ".join(raw.split()).strip(" .-")
        if not item or len(item) > MAX_ITEM_CHARS or not _PLAIN.match(item):
            continue
        words = _WORD.findall(item.lower())
        if not words or any(w not in haystack for w in words):
            continue
        if item.lower() not in (i.lower() for i in items):
            items.append(item)
        if len(items) == MAX_ITEMS:
            break
    return tuple(items)
