"""Node: a "who it's for" mark's result -> a short spoken reply for voice.

In:  the result from recipient_mark.mark_for, the shop (or item) as said,
     the person as said, and how many listed parcels fit
Out: one sentence. WHICH_ONE and NOTHING end in a question so the mic stays
     open.
"""

from __future__ import annotations

from .marks import MARKED, WAITING, WHICH_ONE


def recipient_reply(result: str, which: str, person: str, fits: int) -> str:
    if result == MARKED:
        return f"Done. The parcel from {which} is for {person}."
    if result == WAITING:
        return f"Done. The next parcel from {which} will be for {person}."
    if result == WHICH_ONE:
        return (
            f"There are {fits} parcels from {which}. "
            "What are the last few digits of the tracking number, or what's in it?"
        )
    return "Which parcel is it, and who is it for?"
