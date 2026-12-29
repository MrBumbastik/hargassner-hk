"""Room temperature: placeholder without a room sensor, real value with one."""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

import pytest

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from custom_components.hargassner_hk.const import CONF_DAQ_XML, DOMAIN
from custom_components.hargassner_hk.daq import Frame
from custom_components.hargassner_hk.rooms import RoomSensors

from .conftest import DAQ_XML, PM_LINE, FakeBoiler, async_fire_time_changed
from .test_cloud import _cloud_entity, _setup, cloud_api  # noqa: F401

T0 = datetime(2026, 12, 29, tzinfo=timezone.utc)
# TRA_2 instead of the unknown channel; circuit 2 is the one in the mocked cloud
ROOM_XML = DAQ_XML.replace("name='Xyz Intern' unit=''", "name='TRA_2' unit='°C'")


def _frame(second: int, **analog: float) -> Frame:
    return Frame(analog=analog, digital={}, received=T0 + timedelta(seconds=second))


def _line(room: float) -> str:
    tokens = PM_LINE.split()
    tokens[13] = str(room)
    return " ".join(tokens)


def test_placeholder_is_unknown() -> None:
    rooms = RoomSensors(["tk", "tra_1", "trs_1", "tra_a"])
    for i in range(10):
        assert not rooms.update(_frame(i, tra_1=20.0, tra_a=-20.0, tk=70.0))
    frame = _frame(11, tra_1=20.0, tra_a=-20.0)
    assert rooms.temperature(frame, "tra_1") is None
    assert rooms.temperature(frame, "tra_a") is None
    assert rooms.handles("tra_1") and not rooms.handles("trs_1") and not rooms.handles("tk")


def test_real_sensor_is_found_and_remembered() -> None:
    rooms = RoomSensors(["tra_1", "tra_2"])
    assert not rooms.update(_frame(0, tra_1=21.3, tra_2=20.0))
    assert not rooms.update(_frame(0, tra_1=21.3, tra_2=20.0))  # same frame again
    assert rooms.update(_frame(1, tra_1=21.4, tra_2=20.0))
    assert rooms.detected == {"tra_1"}
    exact = _frame(2, tra_1=20.0, tra_2=20.0)
    assert rooms.circuit_temperature(exact, "1") == 20.0  # a real 20.0 stays visible
    assert rooms.circuit_temperature(exact, "2") is None
    assert rooms.circuit_temperature(exact, "9") is None
    assert RoomSensors(["tra_1"], ["tra_1", "gone"]).detected == {"tra_1"}


@pytest.mark.parametrize("value", [-20.0, 0.0, 120.0])
def test_disconnected_or_garbled_values(value: float) -> None:
    rooms = RoomSensors(["tra_1"])
    for i in range(5):
        assert not rooms.update(_frame(i, tra_1=value))
    rooms.update(_frame(6, tra_1=35.0))  # single garbled line
    rooms.update(_frame(7, tra_1=20.0))
    assert not rooms.detected
    assert RoomSensors(["tra_1"], ["tra_1"]).temperature(_frame(8, tra_1=value), "tra_1") is None


async def _update(hass: HomeAssistant, boiler: FakeBoiler, room: float) -> None:
    boiler.line = _line(room)
    await asyncio.sleep(0.2)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=11))
    await hass.async_block_till_done()


async def test_sensor_and_climate(hass: HomeAssistant, fake_boiler: FakeBoiler, cloud_api, monkeypatch) -> None:  # noqa: F811
    monkeypatch.setattr("tests.test_cloud.DAQ_XML", ROOM_XML)
    fake_boiler.line = _line(20.0)
    entry = await _setup(hass, fake_boiler)
    assert entry.data[CONF_DAQ_XML] == ROOM_XML
    sensor = er.async_get(hass).async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_a_tra_2")
    climate = _cloud_entity(hass, entry, "climate", "heating_circuit_floor_2", "climate")
    await _update(hass, fake_boiler, 20.0)
    assert hass.states.get(sensor).state == "unknown"
    assert hass.states.get(climate).attributes["current_temperature"] is None

    data = entry.runtime_data
    await _update(hass, fake_boiler, 21.5)
    await _update(hass, fake_boiler, 21.5)
    assert float(hass.states.get(sensor).state) == 21.5
    assert hass.states.get(climate).attributes["current_temperature"] == 21.5  # without a cloud update
    assert entry.data["room_sensors"] == ["tra_2"]
    assert entry.runtime_data is data  # storing it must not reload the entry

    fake_boiler.line = _line(20.0)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert float(hass.states.get(sensor).state) == 20.0
    assert hass.states.get(climate).attributes["current_temperature"] == 20.0
