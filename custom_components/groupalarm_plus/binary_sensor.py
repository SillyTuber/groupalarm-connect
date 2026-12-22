"""Läuft gerade ein Alarm?"""

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import GroupAlarmConfigEntry
from .entity import GroupAlarmEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GroupAlarmConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(
        ActiveAlarm(coordinator, org_id, "active") for org_id in coordinator.data
    )


class ActiveAlarm(GroupAlarmEntity, BinarySensorEntity):
    """An, solange ein Alarm läuft."""

    @property
    def is_on(self) -> bool:
        return bool(self.alarm and self.alarm.active)
