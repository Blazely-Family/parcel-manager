"""Number platform: Forget after, Wait after on its way.

Forget after: days after a parcel's "expected by" date (or its last notice, when it has no
date) before it is dropped from the list, so a "delivered" email that never
comes can't nudge forever. 0 = never forget. Saved across restarts.
Default 7.

Wait after on its way: days after a parcel's first "on its way" notice before
the morning nudge counts it ("coming today" always counts). Default 2.
"""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import UnitOfTime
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
    async_add_entities(
        [
            DaysSetting(entry.runtime_data, "forget_after_days", 60),
            DaysSetting(entry.runtime_data, "on_the_way_wait_days", 14),
        ]
    )


class DaysSetting(ParcelEntity, NumberEntity):
    """A whole number of days, saved in the manager's settings."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_native_min_value = 0
    _attr_native_step = 1
    _attr_native_unit_of_measurement = UnitOfTime.DAYS
    _attr_mode = NumberMode.BOX

    def __init__(self, manager, key: str, max_days: int) -> None:
        super().__init__(manager, key)
        self._key = key
        self._attr_native_max_value = max_days

    @property
    def native_value(self) -> float:
        return float(self.manager.settings[self._key])

    async def async_set_native_value(self, value: float) -> None:
        self.manager.set_setting(self._key, int(value))
