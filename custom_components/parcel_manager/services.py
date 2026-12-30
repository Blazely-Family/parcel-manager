"""Actions for scripts and voice: parcel_manager.expected and mark_surprise.

In:  nothing (one Parcel Manager)
Out: a response with `summary` (a short spoken answer, see
     nodes/answer.py), `count`, and `parcels` (who from, status, due by,
     tracking, contents)

Read-only. A script that calls this and returns `summary` lets a voice
assistant answer "is anything coming today?" or "when's my next parcel?".
Surprise parcels come back masked: just "a parcel", no shop, contents or
tracking number.

parcel_manager.mark_collected
In:  shop and/or tracking_end (at least one)
Out: `result` (collected / which_one / none_waiting) and `reply_with`. Takes
     a parcel waiting to be collected off the list, ending its reminders.

`parcels`, `waiting_to_collect` and `missed` (delivery missed, not ready
to pick up yet) rows carry `tracking_end` (last 4) and
`tracking_end_spoken` ("0, 9, 0, 8"). Surprises have none.

parcel_manager.mark_surprise
In:  shop (required), tracking_end (optional: last digits of the number),
     item (optional: what's in it, e.g. a name from the shop's email; picks
     one of several parcels from the same shop)
Out: `result` (marked / waiting / which_one / nothing) and `reply_with`
     (one spoken sentence). There is no un-mark action on purpose: voice
     can't tell who's asking. Use the Clear surprises button instead.
"""

from __future__ import annotations

import voluptuous as vol
from homeassistant.helpers import config_validation as cv
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import ServiceValidationError
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .nodes.answer import spoken_answer
from .nodes.collected import collected_reply
from .nodes.tracking_end import tracking_end, tracking_end_spoken
from .nodes.surprise_reply import surprise_reply

SERVICE_EXPECTED = "expected"
SERVICE_MARK_SURPRISE = "mark_surprise"
SERVICE_MARK_COLLECTED = "mark_collected"
_FIELDS = (
    "sender_name", "status", "by_date", "tracking", "carrier", "contents",
    "collect_place", "collect_by",
)


def _row(p: dict) -> dict:
    """One parcel for the response, plus its tracking number's last 4."""
    return {
        **{k: p.get(k) for k in _FIELDS},
        "tracking_end": tracking_end(p.get("tracking")),
        "tracking_end_spoken": tracking_end_spoken(p.get("tracking")),
    }


def async_register(hass: HomeAssistant) -> None:
    if hass.services.has_service(DOMAIN, SERVICE_EXPECTED):
        return

    async def _expected(call: ServiceCall) -> ServiceResponse:
        entries = hass.config_entries.async_loaded_entries(DOMAIN)
        if not entries:
            raise ServiceValidationError("Parcel Manager isn't set up")
        manager = entries[0].runtime_data
        expected = manager.shown
        waiting = manager.waiting
        missed = manager.missed
        return {
            "summary": spoken_answer(expected, dt_util.now().date(), waiting, missed),
            "count": len(expected),
            "parcels": [_row(p) for p in expected],
            "waiting_to_collect": [_row(p) for p in waiting],
            "missed": [_row(p) for p in missed],
        }

    hass.services.async_register(
        DOMAIN, SERVICE_EXPECTED, _expected, supports_response=SupportsResponse.ONLY
    )

    async def _mark_surprise(call: ServiceCall) -> ServiceResponse:
        entries = hass.config_entries.async_loaded_entries(DOMAIN)
        if not entries:
            raise ServiceValidationError("Parcel Manager isn't set up")
        shop = str(call.data.get("shop") or "").strip()[:60]
        end = str(call.data.get("tracking_end") or "").strip()[:40] or None
        item = str(call.data.get("item") or "").strip()[:80] or None
        result, fits = entries[0].runtime_data.mark_surprise(shop, end, item)
        return {"result": result, "reply_with": surprise_reply(result, shop, fits)}

    hass.services.async_register(
        DOMAIN,
        SERVICE_MARK_SURPRISE,
        _mark_surprise,
        schema=vol.Schema(
            {
                vol.Required("shop"): cv.string,
                vol.Optional("tracking_end"): cv.string,
                vol.Optional("item"): cv.string,
            }
        ),
        supports_response=SupportsResponse.ONLY,
    )

    async def _mark_collected(call: ServiceCall) -> ServiceResponse:
        entries = hass.config_entries.async_loaded_entries(DOMAIN)
        if not entries:
            raise ServiceValidationError("Parcel Manager isn't set up")
        shop = str(call.data.get("shop") or "").strip()[:60] or None
        end = str(call.data.get("tracking_end") or "").strip()[:40] or None
        result, fits = entries[0].runtime_data.mark_collected(shop, end)
        return {"result": result, "reply_with": collected_reply(result, fits)}

    hass.services.async_register(
        DOMAIN,
        SERVICE_MARK_COLLECTED,
        _mark_collected,
        schema=vol.Schema(
            {vol.Optional("shop"): cv.string, vol.Optional("tracking_end"): cv.string}
        ),
        supports_response=SupportsResponse.ONLY,
    )
