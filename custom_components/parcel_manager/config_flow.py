"""Config flow: setting up Parcel Manager, and Configure.

In:  what the person fills in on HA's standard form
Out: one entry holding the IMAP entry, the gate, the phones, the panel
     script, (optionally) the AI Task entity that reads shop emails, and
     (optionally) the people list for "who's it for" (nodes/recipient.py)

The same form is used to set up and to Configure, built once in _schema().
Phones are listed from the Companion app notify actions that exist when the
form opens.
"""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import selector

from .adapters.notify import phone_services
from .const import (
    CONF_GATE,
    CONF_IMAP_ENTRY,
    CONF_PANEL_SCRIPT,
    CONF_PEOPLE,
    CONF_PHONES,
    CONF_SHOP_READER,
    DOMAIN,
    NAME,
)


def _schema(hass: HomeAssistant, current: dict[str, Any]) -> vol.Schema:
    phones = sorted(set(phone_services(hass)) | set(current.get(CONF_PHONES) or []))

    def keep(key: str):
        if current.get(key) not in (None, "", []):
            return {"suggested_value": current[key]}
        return None

    return vol.Schema(
        {
            vol.Required(CONF_IMAP_ENTRY, description=keep(CONF_IMAP_ENTRY)): (
                selector.ConfigEntrySelector(
                    selector.ConfigEntrySelectorConfig(integration="imap")
                )
            ),
            vol.Required(CONF_GATE, description=keep(CONF_GATE)): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="cover")
            ),
            vol.Optional(CONF_PHONES, description=keep(CONF_PHONES)): (
                selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=phones,
                        multiple=True,
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                )
            ),
            vol.Optional(CONF_PANEL_SCRIPT, description=keep(CONF_PANEL_SCRIPT)): (
                selector.EntitySelector(selector.EntitySelectorConfig(domain="script"))
            ),
            vol.Optional(CONF_SHOP_READER, description=keep(CONF_SHOP_READER)): (
                selector.EntitySelector(selector.EntitySelectorConfig(domain="ai_task"))
            ),
            vol.Optional(CONF_PEOPLE, description=keep(CONF_PEOPLE)): (
                selector.TextSelector(selector.TextSelectorConfig(multiline=True))
            ),
        }
    )


class ParcelManagerFlow(ConfigFlow, domain=DOMAIN):
    """Sets up the one Parcel Manager."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        if user_input is not None:
            return self.async_create_entry(title=NAME, data=user_input)
        return self.async_show_form(step_id="user", data_schema=_schema(self.hass, {}))

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return ParcelManagerOptions()


class ParcelManagerOptions(OptionsFlow):
    """Configure: the same fields, starting from what's set now."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        current = {**self.config_entry.data, **self.config_entry.options}
        return self.async_show_form(
            step_id="init", data_schema=_schema(self.hass, current)
        )
