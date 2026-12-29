"""Adapter: whether anyone is home, from Home Assistant's Home zone.

In:  hass
Out: anyone_home() -> True / False, or None when it can't tell

Uses zone.home, whose state is how many people (person entities) are in the
Home zone. Nothing to set up: whoever has a person entity with a tracker
counts.
"""

from __future__ import annotations

from homeassistant.core import HomeAssistant

HOME_ZONE = "zone.home"


def anyone_home(hass: HomeAssistant) -> bool | None:
    state = hass.states.get(HOME_ZONE)
    if state is None:
        return None
    try:
        return int(state.state) > 0
    except (TypeError, ValueError):
        return None
