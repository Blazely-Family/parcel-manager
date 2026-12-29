"""Parcel Manager: expected parcels from carrier emails, and a nudge to open the gate.

In:  the config entry (IMAP entry, gate, phones, panel script)
Out: a ParcelManager (pipeline.py), its entities on one device, and the
     parcel_manager.expected action (services.py)

Changing Configure reloads the entry so it always runs with the settings
shown there.
"""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .pipeline import ParcelManager
from .services import async_register as register_services

PLATFORMS = [
    Platform.SENSOR,
    Platform.BUTTON,
    Platform.SWITCH,
    Platform.TIME,
    Platform.NUMBER,
]

type ParcelConfigEntry = ConfigEntry[ParcelManager]


async def async_setup_entry(hass: HomeAssistant, entry: ParcelConfigEntry) -> bool:
    manager = ParcelManager(hass, entry)
    await manager.async_load()
    entry.runtime_data = manager
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    manager.start()
    register_services(hass)
    entry.async_on_unload(manager.stop)
    entry.async_on_unload(entry.add_update_listener(_reload))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ParcelConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _reload(hass: HomeAssistant, entry: ParcelConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
