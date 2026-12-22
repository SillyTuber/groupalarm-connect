"""Sensoren mit den Einsatzdaten."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import UnitOfLength
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util.location import distance

from .coordinator import Alarm, GroupAlarmConfigEntry, GroupAlarmCoordinator
from .entity import GroupAlarmEntity

MAX_STATE = 255


def _short(text: str | None) -> str | None:
    """Home Assistant erlaubt höchstens 255 Zeichen als Zustand."""
    if text and len(text) > MAX_STATE:
        return text[: MAX_STATE - 1] + "…"
    return text or None


def _distance(hass: HomeAssistant, alarm: Alarm) -> float | None:
    if alarm.latitude is None or alarm.longitude is None:
        return None
    return distance(
        hass.config.latitude, hass.config.longitude, alarm.latitude, alarm.longitude
    )


def _count(key: str) -> Callable[[HomeAssistant, Alarm], int | None]:
    return lambda _, alarm: alarm.feedback[key] if alarm.feedback else None


@dataclass(frozen=True, kw_only=True)
class AlarmSensorDescription(SensorEntityDescription):
    """Wie ein Sensor seinen Wert aus dem Alarm liest."""

    value: Callable[[HomeAssistant, Alarm], Any]
    attributes: Callable[[Alarm], dict[str, Any]] | None = None


SENSORS = (
    AlarmSensorDescription(key="keyword", value=lambda _, a: _short(a.keyword)),
    AlarmSensorDescription(
        key="message",
        value=lambda _, a: _short(a.message),
        attributes=lambda a: {"text": a.message},
    ),
    AlarmSensorDescription(key="address", value=lambda _, a: _short(a.address)),
    AlarmSensorDescription(
        key="distance",
        device_class=SensorDeviceClass.DISTANCE,
        native_unit_of_measurement=UnitOfLength.METERS,
        suggested_unit_of_measurement=UnitOfLength.KILOMETERS,
        suggested_display_precision=1,
        value=_distance,
    ),
    AlarmSensorDescription(
        key="severity",
        value=lambda _, a: a.severity.get("name"),
        attributes=lambda a: {
            "level": a.severity.get("level"),
            "color": a.severity.get("color"),
        },
    ),
    AlarmSensorDescription(
        key="alarm_time",
        device_class=SensorDeviceClass.TIMESTAMP,
        value=lambda _, a: a.start,
        attributes=lambda a: {"alarm_id": a.id, "end": a.end},
    ),
    AlarmSensorDescription(
        key="accepted",
        state_class=SensorStateClass.MEASUREMENT,
        value=_count("positive"),
    ),
    AlarmSensorDescription(
        key="declined",
        state_class=SensorStateClass.MEASUREMENT,
        value=_count("negative"),
    ),
    AlarmSensorDescription(
        key="open",
        state_class=SensorStateClass.MEASUREMENT,
        value=_count("unknown"),
    ),
    AlarmSensorDescription(
        key="own_feedback",
        device_class=SensorDeviceClass.ENUM,
        options=["accepted", "declined", "open", "not_alarmed"],
        value=lambda _, a: a.own_feedback,
    ),
    AlarmSensorDescription(
        key="resources",
        value=lambda _, a: _short(", ".join(a.units + a.labels + a.scenarios)),
        attributes=lambda a: {
            "units": a.units,
            "labels": a.labels,
            "scenarios": a.scenarios,
        },
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GroupAlarmConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    for org_id in coordinator.data:
        async_add_entities(AlarmSensor(coordinator, org_id, d) for d in SENSORS)
        async_add_entities([AvailableUsers(coordinator, org_id, "available_users")])


class AlarmSensor(GroupAlarmEntity, SensorEntity):
    """Ein Wert des laufenden bzw. letzten Alarms."""

    entity_description: AlarmSensorDescription
    # Lange Alarmtexte nicht zusätzlich in der Datenbank ablegen.
    _unrecorded_attributes = frozenset({"text"})

    def __init__(
        self,
        coordinator: GroupAlarmCoordinator,
        org_id: int,
        description: AlarmSensorDescription,
    ) -> None:
        super().__init__(coordinator, org_id, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        return self.entity_description.value(self.hass, self.alarm) if self.alarm else None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self.alarm and self.entity_description.attributes:
            return self.entity_description.attributes(self.alarm)
        return None


class AvailableUsers(GroupAlarmEntity, SensorEntity):
    """Aktuell verfügbare Kräfte der Organisation."""

    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def native_value(self) -> int | None:
        return self.organization.available
