"""Sensor platform: Expected parcels and Last notice.

Expected parcels: how many parcels are on the way or coming today. The
`parcels` attribute lists them (who from, status, expected by, tracking),
most pressing first.
Last notice: the kind of the last carrier email read (e.g. on_the_way,
delivered), with who it was from, its subject and when it was read.
Last email: read or ignored for the last email of any kind, and why
(diagnostic; never the subject, which may hold a sign-in code).
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.helpers.entity import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import ParcelConfigEntry
from .entity import ParcelEntity
from .nodes.notice import KINDS

_PARCEL_FIELDS = ("sender_name", "status", "by_date", "tracking", "carrier", "first_seen", "for", "for_source")


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ParcelConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    manager = entry.runtime_data
    async_add_entities(
        [
            ExpectedSensor(manager),
            LastNoticeSensor(manager),
            LastEmailSensor(manager),
            SurprisesSensor(manager),
        ]
    )


class ExpectedSensor(ParcelEntity, SensorEntity):
    """Number of parcels on the way, with the list as an attribute."""

    _attr_native_unit_of_measurement = "parcels"

    def __init__(self, manager) -> None:
        super().__init__(manager, "expected")

    @property
    def native_value(self) -> int:
        return len(self.manager.expected)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "parcels": [
                {k: p.get(k) for k in _PARCEL_FIELDS} for p in self.manager.shown
            ],
            "ready_to_collect": [
                {k: p.get(k) for k in (*_PARCEL_FIELDS, "collect_place", "collect_by")}
                for p in self.manager.waiting
            ],
            "missed": [
                {k: p.get(k) for k in _PARCEL_FIELDS} for p in self.manager.missed
            ],
        }


class LastNoticeSensor(ParcelEntity, SensorEntity):
    """The last carrier notice read."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = KINDS

    def __init__(self, manager) -> None:
        super().__init__(manager, "last_notice")

    @property
    def native_value(self) -> str | None:
        last = self.manager.last_notice
        return last["kind"] if last else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        last = self.manager.last_notice or {}
        return {k: v for k, v in last.items() if k != "kind"}


class LastEmailSensor(ParcelEntity, SensorEntity):
    """What was decided about the last email, and why (see email_verdict)."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["read", "ignored"]
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, manager) -> None:
        super().__init__(manager, "last_email")

    @property
    def native_value(self) -> str | None:
        last = self.manager.last_email
        return last["result"] if last else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        last = self.manager.last_email or {}
        return {k: v for k, v in last.items() if k != "result"}


class SurprisesSensor(ParcelEntity, SensorEntity):
    """How many surprises are set (listed + waiting). Never says what they are."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, manager) -> None:
        super().__init__(manager, "surprises")

    @property
    def native_value(self) -> int:
        return self.manager.surprise_count
