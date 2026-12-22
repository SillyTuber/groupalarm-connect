"""Zu- und Absage für den laufenden Alarm."""

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import GroupAlarmError
from .coordinator import GroupAlarmConfigEntry, GroupAlarmCoordinator
from .entity import GroupAlarmEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GroupAlarmConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    for org_id in coordinator.data:
        async_add_entities(
            [
                FeedbackButton(coordinator, org_id, "accept", True),
                FeedbackButton(coordinator, org_id, "decline", False),
            ]
        )


class FeedbackButton(GroupAlarmEntity, ButtonEntity):
    """Sendet eine echte Rückmeldung, deshalb ab Werk deaktiviert."""

    _attr_entity_registry_enabled_default = False

    def __init__(
        self, coordinator: GroupAlarmCoordinator, org_id: int, key: str, response: bool
    ) -> None:
        super().__init__(coordinator, org_id, key)
        self._response = response

    @property
    def available(self) -> bool:
        """Nur nutzbar, solange ein Alarm läuft."""
        return super().available and bool(self.alarm and self.alarm.active)

    async def async_press(self) -> None:
        # Der Alarm kann seit der letzten Abfrage beendet worden sein.
        if not self.available:
            raise HomeAssistantError("Es läuft kein Alarm")
        try:
            await self.coordinator.api.send_feedback(
                self.alarm.id, self.coordinator.user_id, self._response
            )
        except GroupAlarmError as err:
            raise HomeAssistantError(f"Rückmeldung nicht gesendet: {err}") from err
        await self.coordinator.async_request_refresh()
