"""Ereignis bei jedem neuen Alarm, gedacht als Auslöser für Automationen."""

from homeassistant.components.event import EventEntity
from homeassistant.core import HomeAssistant, callback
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
        NewAlarm(coordinator, org_id, "new_alarm") for org_id in coordinator.data
    )


class NewAlarm(GroupAlarmEntity, EventEntity):
    """Löst je neuem Alarm genau einmal aus."""

    _attr_event_types = ["alarm"]

    @callback
    def _handle_coordinator_update(self) -> None:
        if self.available:
            for alarm in self.organization.new_alarms:
                self._trigger_event(
                    "alarm",
                    {
                        "alarm_id": alarm.id,
                        "keyword": alarm.keyword,
                        "message": alarm.message,
                        "address": alarm.address,
                        "own_feedback": alarm.own_feedback,
                    },
                )
                self.async_write_ha_state()
        super()._handle_coordinator_update()
