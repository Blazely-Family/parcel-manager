"""Node: a surprise mark's result -> a short spoken reply for voice.

In:  the result from surprise.mark (MARKED, WAITING, WHICH_ONE, NOTHING),
     the shop name as said, and how many listed parcels fit
Out: one sentence. It only repeats the shop name the speaker gave, so it
     gives nothing away. WHICH_ONE ends in a question so the mic stays open.
"""

from __future__ import annotations

from .surprise import MARKED, NOTHING, WAITING, WHICH_ONE


def surprise_reply(result: str, shop: str, fits: int) -> str:
    if result == MARKED:
        return f"Done. The parcel from {shop} is a surprise, so I'll just call it a parcel."
    if result == WAITING:
        return f"Done. The next parcel from {shop} will be a surprise."
    if result == WHICH_ONE:
        return (
            f"There are {fits} parcels from {shop}. "
            "What are the last few digits of the tracking number?"
        )
    return "Which shop is the surprise parcel from?"
