"""Adapter: asking Home Assistant's AI Task action for structured data.

In:  the AI Task entity picked in Configure and a ShopRequest
Out: the model's answer as a dict, or None when the call fails

Uses ai_task.generate_data with a fixed structure, so the answer is always
the same few fields. Which model runs it (and that it has no Home Assistant
tools) is set on the AI Task entity itself.
"""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from ..nodes.shop_email.build_request import ShopRequest

_LOGGER = logging.getLogger(__name__)


async def generate(
    hass: HomeAssistant, entity_id: str, request: ShopRequest
) -> dict[str, Any] | None:
    try:
        response = await hass.services.async_call(
            "ai_task",
            "generate_data",
            {
                "task_name": "Parcel Manager: read a shop email",
                "entity_id": entity_id,
                "instructions": request.instructions,
                "structure": request.structure,
            },
            blocking=True,
            return_response=True,
        )
    except HomeAssistantError as err:
        _LOGGER.warning("Couldn't read a shop email with %s: %s", entity_id, err)
        return None
    data = (response or {}).get("data")
    return data if isinstance(data, dict) else None
