"""Time platform: Morning nudge, and On-the-way nudges until.

Morning nudge: the time each day when, if a parcel is on the way and the
gate is closed, the nudge goes out. Default 08:15.
On-the-way nudges until: when the gate closes, parcels that are only "on its
way" (not "coming today") nudge between the morning nudge and this time.
Default 17:00. Coming-today parcels nudge at any time.
Both are saved across restarts.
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
        [SettingTime(manager, "nudge_time"), SettingTime(manager, "on_the_way_until")]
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
