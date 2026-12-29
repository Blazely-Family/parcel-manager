"""Time platform: Morning nudge.

The time each day when, if a parcel is on the way and the gate is closed,
the nudge goes out. Saved across restarts. Default 08:15.
"""

from __future__ import annotations

from datetime import time

from homeassistant.components.time import TimeEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import ParcelConfigEntry
from .entity import ParcelEntity
from .pipeline import parse_time


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ParcelConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([MorningNudgeTime(entry.runtime_data)])


class MorningNudgeTime(ParcelEntity, TimeEntity):
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, manager) -> None:
        super().__init__(manager, "nudge_time")

    @property
    def native_value(self) -> time:
        return parse_time(self.manager.settings["nudge_time"])

    async def async_set_value(self, value: time) -> None:
        self.manager.set_setting("nudge_time", value.strftime("%H:%M:%S"))
