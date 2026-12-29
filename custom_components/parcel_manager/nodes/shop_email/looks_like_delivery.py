"""Node: is this email worth asking the AI model about?

In:  an Email
Out: True when the subject or body uses delivery words

A cheap first pass so sign-in codes, newsletters and receipts without
shipping don't each cost a model run. It lets through anything that might be
a delivery; the model makes the real call.
"""

from __future__ import annotations

from ..notice import Email

_WORDS = (
    "deliver",
    "shipped",
    "shipping",
    "shipment",
    "dispatch",
    "despatch",
    "on its way",
    "on the way",
    "tracking",
    "courier",
    "parcel",
    "package",
    "ready to collect",
    "ready for collection",
    "ready for pick",
    "collected",
    "picked up",
)


def looks_like_delivery(email: Email) -> bool:
    text = f"{email.subject}\n{email.text}".lower()
    return any(word in text for word in _WORDS)
