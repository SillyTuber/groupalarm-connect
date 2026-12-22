"""Kartenbild mit dem Einsatzort, zusammengesetzt aus OpenStreetMap-Kacheln."""

import asyncio
from io import BytesIO
import logging
import math

import aiohttp
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

from homeassistant.components.image import ImageEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .coordinator import GroupAlarmConfigEntry, GroupAlarmCoordinator
from .entity import GroupAlarmEntity

_LOGGER = logging.getLogger(__name__)

TILE_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
# OpenStreetMap verlangt, dass sich Programme zu erkennen geben.
HEADERS = {
    "User-Agent": "groupalarm-connect (+https://github.com/SillyTuber/groupalarm-connect)"
}
ZOOM = 16
TILE = 256
WIDTH, HEIGHT = 768, 512

# Umriss und Innenfläche von mdi:fire in einem Raster von 24 x 24
# fmt: off
FLAME = (
    ((17.7, 11.2), (16.9, 10.4), (15.6, 9.4), (14.8, 8.7), (14.1, 7.7), (13.6, 6.6),
     (13.4, 5.4), (13.5, 4.2), (13.9, 3.0), (12.4, 3.7), (11.5, 4.3), (10.1, 5.7),
     (9.1, 7.4), (8.6, 9.3), (8.6, 11.3), (9.1, 13.2), (9.1, 13.8), (8.7, 14.1),
     (8.1, 13.9), (7.4, 12.8), (7.0, 10.7), (7.5, 8.6), (6.5, 9.6), (5.8, 10.7),
     (5.3, 11.9), (5.0, 13.2), (5.0, 14.5), (5.3, 16.0), (6.0, 17.7), (6.7, 18.7),
     (7.6, 19.5), (8.7, 20.2), (9.8, 20.7), (11.0, 20.9), (12.3, 21.0), (13.5, 20.9),
     (14.8, 20.6), (16.0, 20.1), (17.0, 19.3), (18.0, 18.2), (18.6, 16.9), (19.0, 15.6),
     (18.9, 14.1), (18.6, 12.7), (18.1, 11.8)),
    ((14.5, 17.5), (13.4, 18.1), (12.1, 18.2), (10.9, 17.7), (10.5, 17.3), (11.7, 16.7),
     (12.4, 15.8), (12.7, 14.8), (12.5, 13.9), (12.3, 13.0), (12.3, 11.8), (12.5, 10.9),
     (13.1, 12.0), (14.2, 13.0), (15.1, 14.1), (15.4, 15.2), (15.3, 16.2)),
)
# fmt: on


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GroupAlarmConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(
        AlarmMap(hass, coordinator, org_id, "map") for org_id in coordinator.data
    )


def _corner(latitude: float, longitude: float) -> tuple[int, int]:
    """Linke obere Bildecke in Kartenpixeln, der Einsatzort liegt mittig."""
    size = TILE * 2**ZOOM
    lat = math.radians(max(-85.0, min(85.0, latitude)))
    x = (longitude + 180) / 360 * size
    y = (1 - math.asinh(math.tan(lat)) / math.pi) / 2 * size
    return int(x - WIDTH / 2), int(y - HEIGHT / 2)


def _compose(corner: tuple[int, int], tiles: dict[tuple[int, int], bytes]) -> bytes:
    """Kacheln zusammensetzen, Markierung und Quellenangabe einzeichnen."""
    image = Image.new("RGB", (WIDTH, HEIGHT), "#dddddd")
    for (x, y), data in tiles.items():
        with Image.open(BytesIO(data)) as tile:
            image.paste(
                tile.convert("RGB"), (x * TILE - corner[0], y * TILE - corner[1])
            )
    # Gedämpfte Farben, ähnlich der Karte von Home Assistant
    image = ImageEnhance.Color(image).enhance(0.45)
    image = Image.blend(image, Image.new("RGB", image.size, "white"), 0.25)
    draw = ImageDraw.Draw(image)
    outer, inner = (
        [(WIDTH / 2 + (x - 12) * 2.2, HEIGHT / 2 + (y - 21) * 2.2) for x, y in shape]
        for shape in FLAME
    )
    draw.line([*outer, *outer[:2]], fill="white", width=6, joint="curve")
    draw.polygon(outer, fill="black")
    draw.polygon(inner, fill="white")

    text, font = "© OpenStreetMap-Mitwirkende", ImageFont.load_default(12)
    box = draw.textbbox((WIDTH - 6, HEIGHT - 5), text, font=font, anchor="rs")
    draw.rectangle((box[0] - 5, box[1] - 4, WIDTH, HEIGHT), fill="white")
    draw.text((WIDTH - 6, HEIGHT - 5), text, font=font, fill="#333333", anchor="rs")

    output = BytesIO()
    image.save(output, "PNG")
    return output.getvalue()


async def _render(hass: HomeAssistant, latitude: float, longitude: float) -> bytes:
    session = async_get_clientsession(hass)
    left, top = corner = _corner(latitude, longitude)

    async def load(x: int, y: int) -> bytes:
        async with session.get(
            TILE_URL.format(z=ZOOM, x=x, y=y),
            headers=HEADERS,
            timeout=aiohttp.ClientTimeout(total=8),
        ) as resp:
            resp.raise_for_status()
            return await resp.read()

    keys = [
        (x, y)
        for x in range(left // TILE, (left + WIDTH - 1) // TILE + 1)
        for y in range(top // TILE, (top + HEIGHT - 1) // TILE + 1)
    ]
    tiles = await asyncio.gather(*(load(x, y) for x, y in keys))
    return await hass.async_add_executor_job(
        _compose, corner, dict(zip(keys, tiles, strict=True))
    )


class AlarmMap(GroupAlarmEntity, ImageEntity):
    """Karte des angezeigten Alarms, wird erst beim Ansehen geladen."""

    _attr_content_type = "image/png"

    def __init__(
        self, hass: HomeAssistant, coordinator: GroupAlarmCoordinator, org_id: int, key: str
    ) -> None:
        GroupAlarmEntity.__init__(self, coordinator, org_id, key)
        ImageEntity.__init__(self, hass)
        self._position: tuple[float, float] | None = None
        self._image: bytes | None = None
        self._update_position()

    def _update_position(self) -> None:
        alarm = self.alarm
        position = None
        if alarm and alarm.latitude is not None and alarm.longitude is not None:
            position = (alarm.latitude, alarm.longitude)
        if position != self._position:
            self._position = position
            self._image = None
            self._attr_image_last_updated = dt_util.utcnow() if position else None

    @callback
    def _handle_coordinator_update(self) -> None:
        if self.available:
            self._update_position()
        super()._handle_coordinator_update()

    async def async_image(self) -> bytes | None:
        if (position := self._position) is None:
            return None
        if self._image is None:
            try:
                image = await _render(self.hass, *position)
            except (aiohttp.ClientError, TimeoutError, OSError) as err:
                _LOGGER.debug("Karte nicht abrufbar: %s", err)
                return None
            # Inzwischen kann ein neuer Alarm angezeigt werden.
            if position == self._position:
                self._image = image
            return image
        return self._image
