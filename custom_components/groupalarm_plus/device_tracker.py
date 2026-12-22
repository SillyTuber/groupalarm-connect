"""Einsatzort als Punkt auf der Karte."""

from homeassistant.components.device_tracker import TrackerEntity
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
        AlarmLocation(coordinator, org_id, "location") for org_id in coordinator.data
    )


class AlarmLocation(GroupAlarmEntity, TrackerEntity):
    """Koordinaten des angezeigten Alarms."""

    @property
    def latitude(self) -> float | None:
        return self.alarm.latitude if self.alarm else None

    @property
    def longitude(self) -> float | None:
        return self.alarm.longitude if self.alarm else None
