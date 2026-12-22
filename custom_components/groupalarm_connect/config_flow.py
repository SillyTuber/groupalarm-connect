"""Einrichtung über die Oberfläche."""

from collections.abc import Mapping
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    SOURCE_REAUTH,
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import CONF_SCAN_INTERVAL, CONF_TOKEN
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import GroupAlarmApi, GroupAlarmAuthError, GroupAlarmError
from .const import (
    CONF_ORGANIZATIONS,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
)

TOKEN_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_TOKEN): TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD)
        )
    }
)


SCAN_INTERVAL_SELECTOR = vol.All(
    NumberSelector(
        NumberSelectorConfig(
            min=MIN_SCAN_INTERVAL,
            max=MAX_SCAN_INTERVAL,
            step=1,
            unit_of_measurement="s",
            mode=NumberSelectorMode.BOX,
        )
    ),
    vol.Coerce(int),
)


class GroupAlarmConfigFlow(ConfigFlow, domain=DOMAIN):
    """Schlüssel prüfen, danach Organisationen auswählen."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> "GroupAlarmOptionsFlow":
        return GroupAlarmOptionsFlow()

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
                    options={CONF_SCAN_INTERVAL: user_input[CONF_SCAN_INTERVAL]},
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
                    ): SelectSelector(SelectSelectorConfig(options=options, multiple=True)),
                    vol.Required(
                        CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL
                    ): SCAN_INTERVAL_SELECTOR,
                }
            ),
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Schlüssel abgelaufen oder gelöscht: neuen abfragen."""
        return await self.async_step_user()


class GroupAlarmOptionsFlow(OptionsFlowWithReload):
    """Abfrageintervall nachträglich ändern."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        current = self.config_entry.options.get(
            CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL
        )
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_SCAN_INTERVAL, default=current
                    ): SCAN_INTERVAL_SELECTOR
                }
            ),
        )
