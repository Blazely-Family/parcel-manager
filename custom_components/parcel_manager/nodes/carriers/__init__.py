"""Node: email -> Notice, by asking each carrier reader in turn.

In:  an Email
Out: a Notice from the first carrier reader that recognises the sender, or
     None when no carrier sent it

To add a carrier: write a module in this folder with a `read(email)` function
that returns a Notice (or None when the email isn't from that carrier), then
add it to READERS below. Nothing else changes.
"""

from __future__ import annotations

from ..notice import Email, Notice
from . import auspost

READERS = [
    auspost.read,
]


def read_notice(email: Email) -> Notice | None:
    """Return the first carrier's reading of the email, or None."""
    for read in READERS:
        notice = read(email)
        if notice is not None:
            return notice
    return None
