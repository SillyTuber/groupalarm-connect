"""Tests gegen eine nachgestellte GroupAlarm-API."""

from datetime import timedelta

from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.groupalarm_plus.api import BASE_URL
from custom_components.groupalarm_plus.const import DOMAIN

UNSET = "0001-01-01T00:00:00Z"
ENDED = "2026-01-01T12:00:00Z"


def make_alarm(alarm_id=100, **changes):
    return {
        "id": alarm_id,
        "message": "Brennt Mülltonne",
        "startDate": "2026-01-01T10:00:00Z",
        "endDate": UNSET,
        "event": {
            "name": "B1 Kleinbrand",
            "severity": {"name": "Hoch", "level": 3, "color": "#ff0000"},
        },
        "optionalContent": {
            "address": "Hauptstraße 1, Musterstadt",
            "latitude": "50.1",
            "longitude": 8.6,
        },
        "feedback": [{"userID": 7, "feedback": False, "state": "WAITING"}],
        "feedbackQuantity": {"positive": 4, "negative": 2, "unknown": 3},
        "alarmResources": {
            "units": [{"name": "LF 20"}],
            "labels": [{"label": {"name": "Atemschutz"}}],
            "scenarios": None,
        },
        **changes,
    }


def mock_api(aioclient_mock, alarms, second_org_status=200):
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{BASE_URL}/user", json={"id": 7, "name": "Max"})
    aioclient_mock.get(
        f"{BASE_URL}/organizations",
        json=[
            {"id": 1, "name": "FF Test", "availableUsers": {"countAvailable": 12}},
            {"id": 2, "name": "FF Zwei"},
        ],
    )
    aioclient_mock.get(
        f"{BASE_URL}/alarms?organization=1&limit=10", json={"alarms": alarms}
    )
    aioclient_mock.get(
        f"{BASE_URL}/alarms?organization=2&limit=10",
        json={"alarms": None},
        status=second_org_status,
    )
    for item in alarms:
        aioclient_mock.get(
            f"{BASE_URL}/alarm/{item['id']}?update_for_user=true", json=item
        )


async def setup(hass, organizations=(1,)):
    await hass.config.async_set_time_zone("UTC")
    hass.config.language = "de"
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="7",
        data={"token": "test", "organizations": list(organizations)},
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def poll(hass, seconds=31):
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=seconds))
    await hass.async_block_till_done(wait_background_tasks=True)


def state(hass, platform, key, org=1):
    entity_id = er.async_get(hass).async_get_entity_id(
        platform, DOMAIN, f"7_{org}_{key}"
    )
    assert entity_id, f"{key} fehlt"
    return hass.states.get(entity_id)


async def test_entities(hass, aioclient_mock):
    mock_api(aioclient_mock, [make_alarm()])
    await setup(hass)

    assert {
        key: state(hass, "sensor", key).state
        for key in (
            "keyword", "message", "address", "severity", "alarm_time", "accepted",
            "declined", "open", "own_feedback", "resources", "available_users",
        )
    } == {
        "keyword": "B1 Kleinbrand",
        "message": "Brennt Mülltonne",
        "address": "Hauptstraße 1, Musterstadt",
        "severity": "Hoch",
        "alarm_time": "2026-01-01T10:00:00+00:00",
        "accepted": "4",
        "declined": "2",
        "open": "3",
        "own_feedback": "open",
        "resources": "LF 20, Atemschutz",
        "available_users": "12",
    }
    assert state(hass, "binary_sensor", "active").state == "on"
    location = state(hass, "device_tracker", "location")
    assert (location.attributes["latitude"], location.attributes["longitude"]) == (50.1, 8.6)
    distance = state(hass, "sensor", "distance")
    assert distance.attributes["unit_of_measurement"] == "km"
    assert float(distance.state) > 1
    assert hass.states.get("sensor.ff_test_stichwort")


async def test_missing_data(hass, aioclient_mock):
    """Karge Alarme und Organisationen ohne Alarm dürfen nichts kaputt machen."""
    mock_api(aioclient_mock, [{"id": 5, "message": "x" * 400, "endDate": ENDED}])
    await setup(hass, (1, 2))

    message = state(hass, "sensor", "message")
    assert len(message.state) == 255
    assert message.attributes["text"] == "x" * 400
    assert state(hass, "binary_sensor", "active").state == "off"
    assert state(hass, "sensor", "own_feedback").state == "not_alarmed"
    for key in ("address", "distance", "accepted", "severity", "resources"):
        assert state(hass, "sensor", key).state == "unknown"
    assert state(hass, "sensor", "keyword", org=2).state == "unknown"
    assert state(hass, "binary_sensor", "active", org=2).state == "off"


@pytest.mark.parametrize(
    ("feedback", "expected"),
    [
        ({"feedback": True, "state": "X"}, "accepted"),
        ({"feedback": False, "state": "X"}, "declined"),
        ({"feedback": False, "state": "WAITING"}, "open"),
    ],
)
async def test_own_feedback(hass, aioclient_mock, feedback, expected):
    mock_api(aioclient_mock, [make_alarm(feedback=[{"userID": 7, **feedback}])])
    await setup(hass)
    assert state(hass, "sensor", "own_feedback").state == expected


async def test_running_alarm_preferred(hass, aioclient_mock):
    mock_api(aioclient_mock, [make_alarm(101, endDate=ENDED), make_alarm(100)])
    await setup(hass)
    assert state(hass, "sensor", "alarm_time").attributes["alarm_id"] == 100


async def test_new_alarm_event(hass, aioclient_mock):
    mock_api(aioclient_mock, [make_alarm(100)])
    await setup(hass)
    assert state(hass, "event", "new_alarm").state == "unknown"

    # Schon wieder beendet, während der alte noch läuft: trotzdem melden.
    mock_api(aioclient_mock, [make_alarm(100), make_alarm(101, endDate=ENDED)])
    await poll(hass)
    event = state(hass, "event", "new_alarm")
    assert event.attributes["alarm_id"] == 101
    assert event.attributes["keyword"] == "B1 Kleinbrand"

    await poll(hass, 62)
    assert state(hass, "event", "new_alarm").state == event.state


async def test_event_survives_error_in_other_org(hass, aioclient_mock):
    mock_api(aioclient_mock, [make_alarm(100)])
    await setup(hass, (1, 2))
    mock_api(aioclient_mock, [make_alarm(101)], second_org_status=500)
    await poll(hass)
    assert state(hass, "sensor", "keyword").state == "unavailable"
    mock_api(aioclient_mock, [make_alarm(101)])
    await poll(hass, 62)
    assert state(hass, "event", "new_alarm").attributes["alarm_id"] == 101


async def test_forbidden_org(hass, aioclient_mock):
    """Fehlende Rechte in einer Organisation stören die andere nicht."""
    mock_api(aioclient_mock, [make_alarm()], second_org_status=403)
    await setup(hass, (1, 2))
    assert state(hass, "sensor", "keyword").state == "B1 Kleinbrand"
    assert state(hass, "sensor", "keyword", org=2).state == "unknown"


async def test_config_flow(hass, aioclient_mock):
    aioclient_mock.get(f"{BASE_URL}/user", status=401)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"token": "falsch"}
    )
    assert result["errors"] == {"base": "invalid_auth"}

    mock_api(aioclient_mock, [make_alarm()])
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"token": " test "}
    )
    assert result["step_id"] == "organizations"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"organizations": ["1"]}
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {"token": "test", "organizations": [1]}


async def test_reauth_and_unload(hass, aioclient_mock):
    mock_api(aioclient_mock, [make_alarm()])
    entry = await setup(hass)
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{BASE_URL}/organizations", status=401)
    await poll(hass)
    flow = hass.config_entries.flow.async_progress()[0]

    mock_api(aioclient_mock, [make_alarm()])
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"token": "neu"}
    )
    await hass.async_block_till_done()
    assert result["reason"] == "reauth_successful"
    assert entry.data["token"] == "neu"

    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED
