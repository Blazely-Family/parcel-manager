"""Adapter: the gate cover picked in Configure.

In:  hass + the gate's cover entity id
Out: whether it is closed, its name, and opening it

"Closed" is the cover's own state. Pick the cover that reads its position
sensor (for example a travel-timer cover), so closed means really closed.
"""

from __future__ import annotations

from homeassistant.const import STATE_CLOSED
from homeassistant.core import HomeAssistant


def is_closed(hass: HomeAssistant, entity_id: str) -> bool:
    state = hass.states.get(entity_id)
    return state is not None and state.state == STATE_CLOSED


def name(hass: HomeAssistant, entity_id: str) -> str:
    state = hass.states.get(entity_id)
    if state is None:
        return "The gate"
    return str(state.attributes.get("friendly_name") or "The gate")


async def open_gate(hass: HomeAssistant, entity_id: str) -> None:
    """Open the gate, unless it is already open or moving."""
    if not is_closed(hass, entity_id):
        return
    await hass.services.async_call(
        "cover", "open_cover", {"entity_id": entity_id}, blocking=False
    )
