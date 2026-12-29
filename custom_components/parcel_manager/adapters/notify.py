"""Adapter: sending a nudge to phones and panels.

In:  the title and message, the action id for "Open for delivery" (or none),
     a tag, the phone notify actions and the panel script picked in Configure
Out: a phone notification on each picked phone (with an "Open for delivery"
     button when an action id is given), and one run of the panel script
     with the message

Phones: Home Assistant Companion app notify actions (notify.mobile_app_*).
The button asks for the phone to be unlocked before it runs, so a locked
phone on a bench can't open the gate. Each nudge replaces the last one
(same tag), so the lock screen never fills up with them. Collection alerts
use their own tag (TAG_COLLECT) and no button, so they don't replace a nudge;
missed and delivered-while-out alerts use TAG_NEWS.

Panels: any script with a `message` field (for example one that speaks on
wall panels). Panels have no button; the gate is opened from the panel's
usual controls.
"""

from __future__ import annotations

import logging

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

_LOGGER = logging.getLogger(__name__)

PHONE_PREFIX = "mobile_app_"
TAG = "parcel-manager"
TAG_COLLECT = "parcel-manager-collect"
TAG_NEWS = "parcel-manager-news"  # missed / delivered while out


def phone_services(hass: HomeAssistant) -> list[str]:
    """The Companion app notify actions there are now, e.g. mobile_app_pixel."""
    return sorted(
        name
        for name in hass.services.async_services().get("notify", {})
        if name.startswith(PHONE_PREFIX)
    )


async def send_to_phones(
    hass: HomeAssistant,
    services: list[str],
    title: str,
    message: str,
    action_id: str | None,
    action_title: str,
    tag: str = TAG,
) -> None:
    data: dict = {"tag": tag}
    if action_id:
        data["actions"] = [
            {
                "action": action_id,
                "title": action_title,
                "authenticationRequired": True,
            }
        ]
    for service in services:
        try:
            await hass.services.async_call(
                "notify",
                service,
                {"title": title, "message": message, "data": data},
                blocking=True,
            )
        except HomeAssistantError as err:
            _LOGGER.warning("Couldn't notify %s: %s", service, err)


async def announce_on_panels(
    hass: HomeAssistant, script_entity: str | None, message: str
) -> None:
    if not script_entity:
        return
    try:
        await hass.services.async_call(
            "script",
            "turn_on",
            {"entity_id": script_entity, "variables": {"message": message}},
            blocking=False,
        )
    except HomeAssistantError as err:
        _LOGGER.warning("Couldn't run %s: %s", script_entity, err)
