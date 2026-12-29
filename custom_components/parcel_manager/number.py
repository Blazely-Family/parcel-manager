"""Number platform: Forget after.

Days after a parcel's "expected by" date (or its last notice, when it has no
date) before it is dropped from the list, so a "delivered" email that never
comes can't nudge forever. 0 = never forget. Saved across restarts.
Default 7.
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
    async_add_entities([ForgetAfter(entry.runtime_data)])


class ForgetAfter(ParcelEntity, NumberEntity):
    _attr_entity_category = EntityCategory.CONFIG
    _attr_native_min_value = 0
    _attr_native_max_value = 60
    _attr_native_step = 1
    _attr_native_unit_of_measurement = UnitOfTime.DAYS
    _attr_mode = NumberMode.BOX

    def __init__(self, manager) -> None:
        super().__init__(manager, "forget_after_days")

    @property
    def native_value(self) -> float:
        return float(self.manager.settings["forget_after_days"])

    async def async_set_native_value(self, value: float) -> None:
        self.manager.set_setting("forget_after_days", int(value))
