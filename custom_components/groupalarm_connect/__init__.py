"""Groupalarm Connect: Einsatzdaten aus GroupAlarm in Home Assistant."""

from pathlib import Path

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from .const import DOMAIN
from .coordinator import GroupAlarmConfigEntry, GroupAlarmCoordinator

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
MAP_CARD = "map_card.js"

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.CALENDAR,
    Platform.DEVICE_TRACKER,
    Platform.EVENT,
    Platform.IMAGE,
    Platform.SENSOR,
    Platform.SWITCH,
]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Dashboard-Karte bereitstellen, ohne dass man eine Ressource anlegen muss."""
    if "frontend" in hass.config.components:
        from homeassistant.components.frontend import add_extra_js_url
        from homeassistant.components.http import StaticPathConfig

        url = f"/{DOMAIN}/{MAP_CARD}"
        await hass.http.async_register_static_paths(
            [StaticPathConfig(url, str(Path(__file__).parent / MAP_CARD), True)]
        )
        version = (await async_get_integration(hass, DOMAIN)).version
        add_extra_js_url(hass, f"{url}?v={version}")
    return True


async def async_setup_entry(hass: HomeAssistant, entry: GroupAlarmConfigEntry) -> bool:
    entry.runtime_data = GroupAlarmCoordinator(hass, entry)
    await entry.runtime_data.async_config_entry_first_refresh()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: GroupAlarmConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
