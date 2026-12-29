"""Adapter: asking Home Assistant's AI Task action for structured data.

In:  the AI Task entity picked in Configure and a ShopRequest (generate), or
     any instructions + structure (generate_data, e.g. reminder words)
Out: the model's answer as a dict, or None when the call fails or is slow

Uses ai_task.generate_data with a fixed structure, so the answer is always
the same few fields. Which model runs it (and that it has no Home Assistant
tools) is set on the AI Task entity itself.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from ..nodes.shop_email.build_request import ShopRequest

_LOGGER = logging.getLogger(__name__)


async def generate_data(
    hass: HomeAssistant,
    entity_id: str,
    task_name: str,
    instructions: str,
    structure: dict[str, Any],
    timeout: float | None = None,
) -> dict[str, Any] | None:
    call = hass.services.async_call(
        "ai_task",
        "generate_data",
        {
            "task_name": task_name,
            "entity_id": entity_id,
            "instructions": instructions,
            "structure": structure,
        },
        blocking=True,
        return_response=True,
    )
    try:
        response = await (asyncio.wait_for(call, timeout) if timeout else call)
    except (HomeAssistantError, TimeoutError) as err:
        _LOGGER.warning("%s with %s didn't answer: %s", task_name, entity_id, err or "too slow")
        return None
    data = (response or {}).get("data")
    return data if isinstance(data, dict) else None


async def generate(
    hass: HomeAssistant, entity_id: str, request: ShopRequest
) -> dict[str, Any] | None:
    return await generate_data(
        hass,
        entity_id,
        "Parcel Manager: read a shop email",
        request.instructions,
        request.structure,
    )
