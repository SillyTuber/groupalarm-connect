"""Termine der Organisation."""

from datetime import datetime, timedelta
import logging
from typing import Any

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .api import GroupAlarmError
from .coordinator import GroupAlarmConfigEntry, GroupAlarmCoordinator, parse_time
from .entity import GroupAlarmEntity

_LOGGER = logging.getLogger(__name__)

# Termine ändern sich selten, die Alarme werden unabhängig davon abgefragt.
SCAN_INTERVAL = timedelta(minutes=15)
LOOKAHEAD = timedelta(days=30)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GroupAlarmConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(
        [Appointments(coordinator, org_id, "appointments") for org_id in coordinator.data],
        update_before_add=True,
    )


def _event(raw: dict[str, Any]) -> CalendarEvent | None:
    start, end = parse_time(raw.get("startDate")), parse_time(raw.get("endDate"))
    if start is None:
        return None
    return CalendarEvent(
        summary=raw.get("name") or "Termin",
        start=dt_util.as_local(start),
        end=dt_util.as_local(max(start, end or start)),
        description=raw.get("description") or None,
    )


class Appointments(GroupAlarmEntity, CalendarEntity):
    """Kalender mit eigener, seltenerer Abfrage."""

    def __init__(
        self, coordinator: GroupAlarmCoordinator, org_id: int, key: str
    ) -> None:
        super().__init__(coordinator, org_id, key)
        self._events: list[CalendarEvent] = []

    @property
    def should_poll(self) -> bool:
        return True

    @property
    def event(self) -> CalendarEvent | None:
        """Laufender oder nächster Termin."""
        now = dt_util.now()
        return next((e for e in self._events if e.end > now), None)

    async def async_update(self) -> None:
        now = dt_util.utcnow()
        try:
            self._events = await self._fetch(now, now + LOOKAHEAD)
        except GroupAlarmError as err:
            _LOGGER.debug("Termine nicht abrufbar: %s", err)

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        try:
            return await self._fetch(start_date, end_date)
        except GroupAlarmError as err:
            raise HomeAssistantError(f"Termine nicht abrufbar: {err}") from err

    async def _fetch(self, start: datetime, end: datetime) -> list[CalendarEvent]:
        raw = await self.coordinator.api.appointments(self._org_id, start, end)
        return sorted(filter(None, map(_event, raw)), key=lambda e: e.start)
