"""Schlanker Client für die GroupAlarm-API."""

from datetime import UTC, datetime
from typing import Any

import aiohttp

BASE_URL = "https://app.groupalarm.com/api/v1"


class GroupAlarmError(Exception):
    """Die Anfrage ist fehlgeschlagen."""


class GroupAlarmAuthError(GroupAlarmError):
    """Der API-Schlüssel wurde abgelehnt."""


class GroupAlarmForbiddenError(GroupAlarmError):
    """Dem Nutzer fehlt das Recht für diese Daten."""


class GroupAlarmApi:
    """Zugriff mit einem persönlichen API-Schlüssel."""

    def __init__(self, session: aiohttp.ClientSession, token: str) -> None:
        self._session = session
        self._headers = {"Personal-Access-Token": token}

    async def _get(self, path: str, **params: Any) -> Any:
        return await self._request("GET", path, params=params)

    async def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        try:
            async with self._session.request(
                method,
                f"{BASE_URL}/{path}",
                headers=self._headers,
                **kwargs,
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                if resp.status == 401:
                    raise GroupAlarmAuthError("API-Schlüssel ungültig")
                if resp.status == 403:
                    raise GroupAlarmForbiddenError(f"Kein Zugriff auf {path}")
                resp.raise_for_status()
                return await resp.json() if method == "GET" else None
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise GroupAlarmError(f"{path}: {err or type(err).__name__}") from err

    async def user(self) -> dict[str, Any]:
        return await self._get("user")

    async def organizations(self) -> list[dict[str, Any]]:
        return await self._get("organizations") or []

    async def alarms(self, organization_id: int) -> list[dict[str, Any]]:
        data = await self._get("alarms", organization=organization_id, limit=10)
        return data.get("alarms") or []

    async def alarm(self, alarm_id: int) -> dict[str, Any]:
        """Einzelner Alarm, Platzhalter im Text sind für den Nutzer ersetzt."""
        return await self._get(f"alarm/{alarm_id}", update_for_user="true")

    async def availability(self) -> list[dict[str, Any]]:
        """Eigene Verfügbarkeit, allgemein und je Organisation."""
        return await self._get("user/availability") or []

    async def appointments(
        self, organization_id: int, start: datetime, end: datetime
    ) -> list[dict[str, Any]]:
        return (
            await self._get(
                "appointments/calendar",
                type="organization",
                organization_id=organization_id,
                start=start.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
                end=end.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            )
            or []
        )

    async def send_feedback(self, alarm_id: int, user_id: int, response: bool) -> None:
        await self._request(
            "POST",
            "messaging/feedback",
            json={"alarmID": alarm_id, "userID": user_id, "response": response},
        )

    async def set_availability(
        self, organization_id: int, user_id: int, available: bool
    ) -> None:
        await self._request(
            "PUT",
            "user/availability",
            json={
                "organizationID": organization_id,
                "userID": user_id,
                "preference": available,
            },
        )
