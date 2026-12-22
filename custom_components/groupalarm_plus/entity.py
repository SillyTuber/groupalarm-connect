"""Gemeinsame Basis aller Entitäten."""

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import Alarm, GroupAlarmCoordinator, Organization


class GroupAlarmEntity(CoordinatorEntity[GroupAlarmCoordinator]):
    """Entität einer Organisation."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: GroupAlarmCoordinator, org_id: int, key: str) -> None:
        super().__init__(coordinator)
        self._org_id = org_id
        self._attr_translation_key = key
        self._attr_unique_id = f"{coordinator.user_id}_{org_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{coordinator.user_id}_{org_id}")},
            name=self.organization.name,
            manufacturer="GroupAlarm",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url="https://app.groupalarm.com",
        )

    @property
    def available(self) -> bool:
        return super().available and self._org_id in self.coordinator.data

    @property
    def organization(self) -> Organization:
        return self.coordinator.data[self._org_id]

    @property
    def alarm(self) -> Alarm | None:
        return self.organization.alarm
