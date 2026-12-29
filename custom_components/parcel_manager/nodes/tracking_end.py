"""Node: tracking number -> its last few characters, written and spoken.

In:  a tracking number (or None, e.g. for a masked surprise)
Out: tracking_end() -> "0908" (last 4 letters/digits, upper case) or None
     tracking_end_spoken() -> "0, 9, 0, 8" for a voice assistant, so each
     character is read out on its own and the model never has to pick
     characters off a long number itself
"""

from __future__ import annotations

from .ledger import tracking_tail

LENGTH = 4


def tracking_end(tracking: str | None) -> str | None:
    tail = tracking_tail(tracking)[-LENGTH:]
    return tail or None


def tracking_end_spoken(tracking: str | None) -> str | None:
    tail = tracking_end(tracking)
    return ", ".join(tail) if tail else None
