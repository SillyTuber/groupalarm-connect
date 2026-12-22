"""Fragt GroupAlarm regelmäßig ab und bereitet die Daten auf."""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_SCAN_INTERVAL, CONF_TOKEN
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import (
    GroupAlarmApi,
    GroupAlarmAuthError,
    GroupAlarmError,
    GroupAlarmForbiddenError,
)
from .const import CONF_ORGANIZATIONS, DEFAULT_SCAN_INTERVAL, DOMAIN

_LOGGER = logging.getLogger(__name__)

type GroupAlarmConfigEntry = ConfigEntry[GroupAlarmCoordinator]


@dataclass
class Alarm:
    """Der angezeigte Alarm einer Organisation."""

    id: int
    active: bool
    keyword: str | None
    message: str | None
    address: str | None
    latitude: float | None
    longitude: float | None
    severity: dict[str, Any]
    start: datetime | None
    end: datetime | None
    feedback: dict[str, int] | None
    own_feedback: str
    units: list[str]
    labels: list[str]
    scenarios: list[str]


@dataclass
class Organization:
    """Eine Organisation mit ihrem aktuellen bzw. letzten Alarm."""

    name: str
    available: int | None = None
    own_available: bool | None = None
    alarm: Alarm | None = None
    newest_id: int | None = None
    # Alarme, die seit der letzten Abfrage dazugekommen sind.
    new_alarms: list[Alarm] = field(default_factory=list)


def parse_time(value: str | None) -> datetime | None:
    """Zeitstempel lesen. GroupAlarm meldet "nicht gesetzt" auch als Jahr 1."""
    parsed = dt_util.parse_datetime(value) if value else None
    return parsed if parsed and parsed.year > 1 else None


def _is_active(raw: dict[str, Any]) -> bool:
    end = parse_time(raw.get("endDate"))
    return end is None or end > dt_util.utcnow()


def _coordinates(content: dict[str, Any]) -> tuple[float | None, float | None]:
    try:
        lat, lon = float(content["latitude"]), float(content["longitude"])
    except (KeyError, TypeError, ValueError):
        return None, None
    if (lat, lon) == (0, 0) or not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None, None
    return lat, lon


def _own_feedback(raw: dict[str, Any], user_id: int) -> str:
    own = [f for f in raw.get("feedback") or [] if f.get("userID") == user_id]
    if not own:
        return "not_alarmed"
    if any(f.get("feedback") for f in own):
        return "accepted"
    if any(f.get("state") == "WAITING" for f in own):
        return "open"
    return "declined"


def _parse_alarm(raw: dict[str, Any], user_id: int) -> Alarm:
    event = raw.get("event") or {}
    content = raw.get("optionalContent")
    content = content if isinstance(content, dict) else {}
    resources = raw.get("alarmResources") or {}
    quantity = raw.get("feedbackQuantity")
    latitude, longitude = _coordinates(content)
    return Alarm(
        id=raw["id"],
        active=_is_active(raw),
        keyword=event.get("name") or None,
        message=raw.get("message") or None,
        address=content.get("address") or None,
        latitude=latitude,
        longitude=longitude,
        severity=event.get("severity") or {},
        start=parse_time(raw.get("startDate")),
        end=parse_time(raw.get("endDate")),
        feedback=quantity
        and {k: quantity.get(k, 0) for k in ("positive", "negative", "unknown")},
        own_feedback=_own_feedback(raw, user_id),
        units=[u["name"] for u in resources.get("units") or []],
        labels=[item["label"]["name"] for item in resources.get("labels") or []],
        scenarios=[s["name"] for s in resources.get("scenarios") or []],
    )


class GroupAlarmCoordinator(DataUpdateCoordinator[dict[int, Organization]]):
    """Eine gemeinsame Abfrage für alle Entitäten."""

    config_entry: GroupAlarmConfigEntry

    def __init__(self, hass: HomeAssistant, entry: GroupAlarmConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(
                seconds=entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
            ),
        )
        self.api = GroupAlarmApi(async_get_clientsession(hass), entry.data[CONF_TOKEN])
        self.user_id = int(entry.unique_id)
        self._last_ids: dict[int, int] = {}

    async def _async_update_data(self) -> dict[int, Organization]:
        selected = self.config_entry.data[CONF_ORGANIZATIONS]
        try:
            data = {
                org["id"]: await self._organization(org)
                for org in await self.api.organizations()
                if org["id"] in selected
            }
            await self._add_own_availability(data)
        except GroupAlarmAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except GroupAlarmError as err:
            raise UpdateFailed(str(err)) from err
        # Erst merken, wenn alles geklappt hat. Sonst ginge bei einem Fehler
        # in einer Organisation der neue Alarm einer anderen verloren.
        for org_id, org in data.items():
            if org.newest_id is not None:
                self._last_ids[org_id] = max(
                    org.newest_id, self._last_ids.get(org_id, 0)
                )
        return data

    async def _add_own_availability(self, data: dict[int, Organization]) -> None:
        """Nebensache: Ein Fehler hier darf die Alarme nicht aufhalten."""
        try:
            own = await self.api.availability()
        except GroupAlarmError as err:
            _LOGGER.debug("Verfügbarkeit nicht abrufbar: %s", err)
            return
        # Ohne Organisation (0) ist es die allgemeine Einstellung des Kontos.
        preferences = {a.get("organizationID") or 0: a.get("preference") for a in own}
        for org_id, org in data.items():
            org.own_available = preferences.get(org_id, preferences.get(0))

    async def _organization(self, raw: dict[str, Any]) -> Organization:
        org_id = raw["id"]
        org = Organization(
            name=raw["name"],
            # "Total" zählt Untergruppen mit.
            available=(
                raw.get("availableUsersTotal") or raw.get("availableUsers") or {}
            ).get("countAvailable"),
        )
        try:
            alarms = await self.api.alarms(org_id)
        except GroupAlarmForbiddenError as err:
            _LOGGER.debug("Organisation %s: %s", org_id, err)
            return org

        alarms.sort(key=lambda a: a["id"], reverse=True)
        last_id = self._last_ids.get(org_id)
        org.newest_id = alarms[0]["id"] if alarms else 0

        if alarms:
            # Neuester laufender Alarm, sonst der letzte beendete.
            current = next((a for a in alarms if _is_active(a)), alarms[0])
            org.alarm = await self._details(current)
            # Beim ersten Abruf nach dem Start gilt nichts als neu.
            if last_id is not None:
                org.new_alarms = [
                    org.alarm if a["id"] == org.alarm.id else await self._details(a)
                    for a in reversed(alarms)
                    if a["id"] > last_id
                ]
        return org

    async def _details(self, raw: dict[str, Any]) -> Alarm:
        try:
            raw = await self.api.alarm(raw["id"])
        except GroupAlarmForbiddenError:
            pass  # Dann reichen die Angaben aus der Liste.
        return _parse_alarm(raw, self.user_id)
