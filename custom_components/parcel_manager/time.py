"""Time platform: Morning nudge, Deliveries from, Deliveries until.

Morning nudge: the time each day when, if a parcel is on the way and the
gate is closed, the nudge goes out. Default 08:15.
Deliveries from / until: straight-away nudges (the gate closing, or a
"coming today" email arriving) only go out between these. Default 07:00 to
18:00. See nodes/delivery_hours.py.
All are saved across restarts.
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
    manager = entry.runtime_data
    async_add_entities(
        [
            SettingTime(manager, "nudge_time"),
            SettingTime(manager, "delivery_start"),
            SettingTime(manager, "delivery_end"),
        ]
    )


class SettingTime(ParcelEntity, TimeEntity):
    """One time setting; the key is both the translation key and the setting."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, manager, key: str) -> None:
        super().__init__(manager, key)
        self._key = key

    @property
    def native_value(self) -> time:
        return parse_time(self.manager.settings[self._key])

    async def async_set_value(self, value: time) -> None:
        self.manager.set_setting(self._key, value.strftime("%H:%M:%S"))
