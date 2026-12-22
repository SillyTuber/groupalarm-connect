"""Einrichtung über die Oberfläche."""

from collections.abc import Mapping
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import SOURCE_REAUTH, ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_TOKEN
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import GroupAlarmApi, GroupAlarmAuthError, GroupAlarmError
from .const import CONF_ORGANIZATIONS, DOMAIN

TOKEN_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_TOKEN): TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD)
        )
    }
)


class GroupAlarmConfigFlow(ConfigFlow, domain=DOMAIN):
    """Schlüssel prüfen, danach Organisationen auswählen."""

    VERSION = 1

    def __init__(self) -> None:
        self._token = ""
        self._user_name = ""
        self._organizations: list[dict[str, Any]] = []

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            self._token = user_input[CONF_TOKEN].strip()
            api = GroupAlarmApi(async_get_clientsession(self.hass), self._token)
            try:
                user = await api.user()
                self._organizations = await api.organizations()
            except GroupAlarmAuthError:
                errors["base"] = "invalid_auth"
            except GroupAlarmError:
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(str(user["id"]))
                if self.source == SOURCE_REAUTH:
                    self._abort_if_unique_id_mismatch(reason="wrong_account")
                    return self.async_update_reload_and_abort(
                        self._get_reauth_entry(), data_updates={CONF_TOKEN: self._token}
                    )
                self._abort_if_unique_id_configured()
                if not self._organizations:
                    return self.async_abort(reason="no_organizations")
                self._user_name = user.get("name") or "GroupAlarm"
                return await self.async_step_organizations()

        return self.async_show_form(
            step_id="user", data_schema=TOKEN_SCHEMA, errors=errors
        )

    async def async_step_organizations(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            if selected := [int(org) for org in user_input[CONF_ORGANIZATIONS]]:
                return self.async_create_entry(
                    title=self._user_name,
                    data={CONF_TOKEN: self._token, CONF_ORGANIZATIONS: selected},
                )
            errors["base"] = "no_selection"

        options = [
            SelectOptionDict(value=str(org["id"]), label=org["name"])
            for org in self._organizations
        ]
        return self.async_show_form(
            step_id="organizations",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_ORGANIZATIONS, default=[o["value"] for o in options]
                    ): SelectSelector(SelectSelectorConfig(options=options, multiple=True))
                }
            ),
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Schlüssel abgelaufen oder gelöscht: neuen abfragen."""
        return await self.async_step_user()
