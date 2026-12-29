"""Node: "I've picked up the parcel from X" -> take it off the list.

In:  the parcel list, a shop name and/or the end of a tracking number
Out: (new parcel list, result, how many fit); the input is never changed

Only parcels waiting to be collected (or missed, in case it was picked up
before the "ready" email came) count. Matching uses ledger.fits, so
"from Example Shop" and "ending in 1234" both work.
- One fits: it leaves the list (COLLECTED), and its morning reminders stop.
- Two or more fit and nothing narrows it down: WHICH_ONE, nothing changes.
- None fits: NONE_WAITING, nothing changes.
The reply (collected_reply) only repeats what the speaker said, so a
surprise parcel gives nothing away.
"""

from __future__ import annotations

from .ledger import HELD, Parcels, fits

COLLECTED = "collected"
WHICH_ONE = "which_one"
NONE_WAITING = "none_waiting"


def mark_collected(
    parcels: Parcels, shop: str | None, tracking_end: str | None
) -> tuple[Parcels, str, int]:
    waiting = [
        k
        for k, p in parcels.items()
        if p["status"] in HELD and fits(p, shop, tracking_end)
    ]
    if not waiting:
        return parcels, NONE_WAITING, 0
    if len(waiting) > 1:
        return parcels, WHICH_ONE, len(waiting)
    return {k: v for k, v in parcels.items() if k != waiting[0]}, COLLECTED, 1


def collected_reply(result: str, fits_count: int) -> str:
    if result == COLLECTED:
        return "Done, that one's ticked off, so no more pick-up reminders for it."
    if result == WHICH_ONE:
        return (
            f"There are {fits_count} parcels like that waiting to be picked up. "
            "What are the last few characters of the tracking number?"
        )
    return "I can't see a parcel like that waiting to be picked up."
