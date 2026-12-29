"""Adapter: Home Assistant's IMAP integration -> Email.

In:  an `imap_content` event from the IMAP entry picked in Configure
Out: an Email with the body as plain text, and seen_id() for "already read"

The event carries the sender, subject, date and uid, and the body only when
"text" is ticked in the IMAP entry's options (and then only the first 2 KB).
So the body is always fetched in full with the `imap.fetch` action instead.
The mailbox itself is never changed: nothing is marked read, moved or
deleted.
"""

from __future__ import annotations

import logging
from datetime import date, datetime
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from ..nodes.clean_text import clean_text
from ..nodes.notice import Email

_LOGGER = logging.getLogger(__name__)

EVENT_IMAP_CONTENT = "imap_content"


def is_from_entry(event_data: dict[str, Any], entry_id: str) -> bool:
    """True when the event came from the picked IMAP entry."""
    return event_data.get("entry_id") == entry_id


def seen_id(event_data: dict[str, Any]) -> str:
    """Names one email for "already read": its uid AND its date.

    The uid alone isn't enough: a mailbox can hand out the same uid again
    (e.g. after emails are deleted or the mailbox is rebuilt), and a new
    email would then be skipped as already read.
    """
    uid = str(event_data.get("uid") or "")
    if not uid:
        return ""
    when = event_data.get("date")
    when = when.isoformat() if isinstance(when, datetime) else str(when or "")
    return f"{uid}|{when}"


def _received(value: Any) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value).date()
        except ValueError:
            return None
    return None


async def _fetch_text(hass: HomeAssistant, entry_id: str, uid: str) -> str | None:
    try:
        response = await hass.services.async_call(
            "imap",
            "fetch",
            {"entry": entry_id, "uid": uid},
            blocking=True,
            return_response=True,
        )
    except HomeAssistantError as err:
        _LOGGER.warning("Couldn't fetch email %s: %s", uid, err)
        return None
    return (response or {}).get("text")


async def email_from_event(
    hass: HomeAssistant, event_data: dict[str, Any], entry_id: str
) -> Email:
    """Build an Email from the event, fetching the full body."""
    uid = str(event_data.get("uid") or "")
    body = await _fetch_text(hass, entry_id, uid) if uid else None
    if body is None:
        body = event_data.get("text")
    return Email(
        sender=str(event_data.get("sender") or ""),
        subject=str(event_data.get("subject") or ""),
        text=clean_text(body),
        received=_received(event_data.get("date")),
    )
