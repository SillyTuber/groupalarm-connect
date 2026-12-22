"""Eigene Verfügbarkeit in der Organisation."""

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import GroupAlarmError
from .coordinator import GroupAlarmConfigEntry
from .entity import GroupAlarmEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GroupAlarmConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(
        OwnAvailability(coordinator, org_id, "own_availability")
        for org_id in coordinator.data
    )


class OwnAvailability(GroupAlarmEntity, SwitchEntity):
    """An, wenn der Nutzer für diese Organisation verfügbar ist."""

    # Ändert echte Einsatzdaten, deshalb ab Werk deaktiviert.
    _attr_entity_registry_enabled_default = False

    @property
    def is_on(self) -> bool | None:
        return self.organization.own_available

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._set(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._set(False)

    async def _set(self, value: bool) -> None:
        try:
            await self.coordinator.api.set_availability(
                self._org_id, self.coordinator.user_id, value
            )
        except GroupAlarmError as err:
            raise HomeAssistantError(f"Verfügbarkeit nicht geändert: {err}") from err
        self.organization.own_available = value
        self.async_write_ha_state()
        await self.coordinator.async_request_refresh()
