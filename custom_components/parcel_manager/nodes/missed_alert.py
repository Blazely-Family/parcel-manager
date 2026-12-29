"""Node: a "we missed you" notice -> whether to tell people, and the words.

In:  whether nudges are on, the Notice, today; then the listed parcel
     (already masked when a surprise, see surprise.mask) and whether anyone
     is home (True / False / None when it can't tell)
Out: missed_alert_due() -> True / False
     missed_message() -> (title, message), e.g.
     ("Missed a parcel", "Oh no, it looks like we've missed a parcel from
      Example Shop. I'll let you know when it's ready to pick up.")

Worded for whether anyone was home: with nobody home it says the parcel came
while everyone was out. When it can't tell, it uses the home wording.
Old emails read late (e.g. after a restart, or forwarded old ones) don't
set it off.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from .notice import ATTEMPTED, Notice

TITLE = "Missed a parcel"
_LATER = " I'll let you know when it's ready to pick up."


def missed_alert_due(enabled: bool, notice: Notice, today: date) -> bool:
    if not enabled or notice.kind != ATTEMPTED:
        return False
    return notice.received is None or notice.received == today


def missed_message(
    parcel: dict[str, Any] | None, anyone_home: bool | None
) -> tuple[str, str]:
    who = (parcel or {}).get("sender_name")
    what = f"a parcel from {who}" if who else "a parcel"
    if anyone_home is False:
        return TITLE, f"Oh no, {what} came while everyone was out." + _LATER
    return TITLE, f"Oh no, it looks like we've missed {what}." + _LATER
