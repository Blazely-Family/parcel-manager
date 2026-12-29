"""Button platform: Open gate for delivery, and Clear parcel list.

Open gate for delivery: opens the gate picked in Configure (only if it is
closed). The same thing the phone notification's button does.
Clear parcel list: forgets every listed parcel, e.g. after one was misread
or its "delivered" email never came.
"""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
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
    manager = entry.runtime_data
    async_add_entities(
        [OpenGateButton(manager), ClearButton(manager), ClearSurprisesButton(manager)]
    )


class OpenGateButton(ParcelEntity, ButtonEntity):
    def __init__(self, manager) -> None:
        super().__init__(manager, "open_gate")

    async def async_press(self) -> None:
        await self.manager.open_gate()


class ClearButton(ParcelEntity, ButtonEntity):
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, manager) -> None:
        super().__init__(manager, "clear_parcels")

    async def async_press(self) -> None:
        self.manager.clear_parcels()


class ClearSurprisesButton(ParcelEntity, ButtonEntity):
    """Forget every surprise mark. Only here, never by voice."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, manager) -> None:
        super().__init__(manager, "clear_surprises")

    async def async_press(self) -> None:
        self.manager.clear_surprises()
