"""Switch platform: Nudges.

On: nudges go out (morning check and same-day notices). Off: parcels are
still tracked, but nobody is nudged. Saved across restarts.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import ParcelConfigEntry
from .entity import ParcelEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ParcelConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([NudgesSwitch(entry.runtime_data)])


class NudgesSwitch(ParcelEntity, SwitchEntity):
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, manager) -> None:
        super().__init__(manager, "nudges_on")

    @property
    def is_on(self) -> bool:
        return bool(self.manager.settings["nudges_on"])

    async def async_turn_on(self, **kwargs: Any) -> None:
        self.manager.set_setting("nudges_on", True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        self.manager.set_setting("nudges_on", False)
