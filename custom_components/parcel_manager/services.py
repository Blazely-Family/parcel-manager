"""Action: parcel_manager.expected - what's on its way, for scripts and voice.

In:  nothing (one Parcel Manager)
Out: a response with `summary` (a short spoken answer, see
     nodes/answer.py), `count`, and `parcels` (who from, status, due by,
     tracking, contents)

Read-only. A script that calls this and returns `summary` lets a voice
assistant answer "is anything coming today?" or "when's my next parcel?".
"""

from __future__ import annotations

from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import ServiceValidationError
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .nodes.answer import spoken_answer

SERVICE_EXPECTED = "expected"
_FIELDS = ("sender_name", "status", "by_date", "tracking", "carrier", "contents")


def async_register(hass: HomeAssistant) -> None:
    if hass.services.has_service(DOMAIN, SERVICE_EXPECTED):
        return

    async def _expected(call: ServiceCall) -> ServiceResponse:
        entries = hass.config_entries.async_loaded_entries(DOMAIN)
        if not entries:
            raise ServiceValidationError("Parcel Manager isn't set up")
        manager = entries[0].runtime_data
        expected = manager.expected
        return {
            "summary": spoken_answer(expected, dt_util.now().date()),
            "count": len(expected),
            "parcels": [{k: p.get(k) for k in _FIELDS} for p in expected],
        }

    hass.services.async_register(
        DOMAIN, SERVICE_EXPECTED, _expected, supports_response=SupportsResponse.ONLY
    )
