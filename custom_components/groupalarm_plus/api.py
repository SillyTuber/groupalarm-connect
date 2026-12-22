"""Schlanker, nur lesender Client für die GroupAlarm-API."""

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
        try:
            async with self._session.get(
                f"{BASE_URL}/{path}",
                headers=self._headers,
                params=params,
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                if resp.status == 401:
                    raise GroupAlarmAuthError("API-Schlüssel ungültig")
                if resp.status == 403:
                    raise GroupAlarmForbiddenError(f"Kein Zugriff auf {path}")
                resp.raise_for_status()
                return await resp.json()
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
