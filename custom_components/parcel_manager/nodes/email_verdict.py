"""Node: what Parcel Manager decided about one email, and why.

In:  the outcome of reading one email (a reason code below), the Email,
     the Notice when one was made, and whether it is a surprise parcel
Out: verdict() -> a plain dict for the "Last email" sensor and the log:
       {"result": "read" | "ignored", "reason": "<code>", "detail": "<words>",
        "from": "<sender's domain>" | None}
     shop_reason() -> the reason code for a shop email the reader turned down

It never holds the subject or body: the mailbox also gets sign-in codes.
A surprise parcel's sender domain is left out (it could name the shop).
"""

from __future__ import annotations

from typing import Any

from .notice import Email, Notice

READ = "read"
IGNORED = "ignored"

# Reason codes and what they mean, in plain words.
CARRIER_NOTICE = "carrier_notice"
SHOP_NOTICE = "shop_notice"
NO_DELIVERY_WORDS = "no_delivery_words"
NO_SHOP_READER = "no_shop_reader"
READER_FAILED = "reader_failed"
READER_SAID_NO = "reader_said_not_a_delivery"
READER_BAD_STATUS = "reader_gave_unknown_status"
CARRIER_NOT_USED = "carrier_kind_not_used"
REPEAT = "repeat"
ALREADY_DELIVERED = "already_delivered"

DETAILS = {
    CARRIER_NOTICE: "Read by a carrier rule",
    SHOP_NOTICE: "Read by the shop email reader",
    NO_DELIVERY_WORDS: "No delivery words, so not sent to the shop email reader",
    NO_SHOP_READER: "Not from a known carrier, and no shop email reader is picked",
    READER_FAILED: "The shop email reader didn't answer",
    READER_SAID_NO: "The shop email reader said it isn't a delivery update",
    READER_BAD_STATUS: "The shop email reader gave a status it doesn't know",
    REPEAT: "Same notice already read (e.g. a second copy)",
    ALREADY_DELIVERED: "About a parcel already delivered",
}


def shop_reason(answer: Any) -> str:
    """Why to_notice() made no Notice from this answer."""
    if not isinstance(answer, dict):
        return READER_FAILED
    if answer.get("is_delivery_update") is not True:
        return READER_SAID_NO
    return READER_BAD_STATUS


def _domain(sender: str) -> str | None:
    address = sender.rsplit("<", 1)[-1].rstrip(">").strip()
    return address.rsplit("@", 1)[-1].lower() if "@" in address else None


def verdict(
    reason: str, email: Email, notice: Notice | None = None, surprise: bool = False
) -> dict[str, Any]:
    out: dict[str, Any] = {
        "result": READ if notice is not None else IGNORED,
        "reason": reason,
        "detail": DETAILS.get(reason, reason),
        "from": None if surprise else _domain(email.sender),
    }
    if notice is not None:
        out["kind"] = notice.kind
    return out
