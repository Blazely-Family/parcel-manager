"""Adapter: saving Parcel Manager's state across restarts.

In:  the state dict from the pipeline
Out: the same dict back after a restart (or the defaults on first run)

Saved: the parcel list, the uids of emails already read, the day the
morning check last ran, the last notice, when the last gate-close nudge went
out, and the settings changed from the device page (morning nudge time,
on-the-way nudges until, forget after, nudges on).
"""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from ..const import (
    DEFAULT_DELIVERY_END,
    DEFAULT_DELIVERY_START,
    DEFAULT_FORGET_AFTER_DAYS,
    DEFAULT_ON_THE_WAY_WAIT_DAYS,
    DEFAULT_NUDGE_TIME,
    DOMAIN,
)

_VERSION = 1
_KEEP_UIDS = 200  # enough to never re-read a recent email


def defaults() -> dict[str, Any]:
    return {
        "parcels": {},
        "seen_uids": [],
        "checked_on": None,
        "collect_alerted_on": None,  # day the last pick-up alert went out
        "last_notice": None,
        "recent_notices": [],  # duplicate.remember: repeats to skip
        "delivered_tracking": [],  # duplicate.remember: recently delivered
        "last_email": None,  # what was decided about the last email (email_verdict)
        "gate_close_nudged_at": None,
        "surprise_marks": [],
        "settings": {
            "nudge_time": DEFAULT_NUDGE_TIME,
            "delivery_start": DEFAULT_DELIVERY_START,
            "delivery_end": DEFAULT_DELIVERY_END,
            "forget_after_days": DEFAULT_FORGET_AFTER_DAYS,
            "on_the_way_wait_days": DEFAULT_ON_THE_WAY_WAIT_DAYS,
            "nudges_on": True,
        },
    }


class ParcelStore:
    """One saved file per config entry."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        self._store: Store[dict[str, Any]] = Store(
            hass, _VERSION, f"{DOMAIN}.{entry_id}"
        )

    async def load(self) -> dict[str, Any]:
        saved = await self._store.async_load() or {}
        state = defaults()
        state.update({k: v for k, v in saved.items() if k != "settings"})
        state["settings"].update(saved.get("settings") or {})
        return state

    def save(self, state: dict[str, Any]) -> None:
        state["seen_uids"] = state["seen_uids"][-_KEEP_UIDS:]
        self._store.async_delay_save(lambda: state, 1)

    async def remove(self) -> None:
        await self._store.async_remove()
