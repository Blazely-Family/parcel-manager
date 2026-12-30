"""Node: a surprise mark's result -> a short spoken reply for voice.

In:  the result from surprise.mark (MARKED, WAITING, WHICH_ONE, NOTHING),
     the shop name as said, how many listed parcels fit, and who it's for
     (when the speaker said)
Out: one sentence. It only repeats what the speaker said, so it gives
     nothing away. WHICH_ONE ends in a question so the mic stays open.
"""

from __future__ import annotations

from .surprise import MARKED, NOTHING, WAITING, WHICH_ONE


def surprise_reply(result: str, shop: str, fits: int, for_person: str | None = None) -> str:
    who = f" for {for_person}" if for_person else ""
    if result == MARKED:
        return f"Done. The parcel from {shop} is a surprise{who}, so I'll just call it a parcel."
    if result == WAITING:
        return f"Done. The next parcel from {shop} will be a surprise{who}."
    if result == WHICH_ONE:
        return (
            f"There are {fits} parcels from {shop}. "
            "What are the last few digits of the tracking number?"
        )
    return "Which shop is the surprise parcel from?"
