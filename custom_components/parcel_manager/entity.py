"""Base entity: puts every Parcel Manager entity on the one Parcel Manager device.

In:  the ParcelManager
Out: device info and a refresh whenever the manager publishes new values
"""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import Entity

from .const import DOMAIN, NAME
from .pipeline import ParcelManager, signal_update


class ParcelEntity(Entity):
    """An entity on the Parcel Manager device."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, manager: ParcelManager, key: str) -> None:
        self.manager = manager
        self._attr_unique_id = f"{manager.entry_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, manager.entry_id)},
            name=NAME,
            manufacturer=NAME,
            model="Parcel tracker",
            entry_type=DeviceEntryType.SERVICE,
        )

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass, signal_update(self.manager.entry_id), self.async_write_ha_state
            )
        )
