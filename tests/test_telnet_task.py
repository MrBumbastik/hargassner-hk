"""Lifecycle of the telnet reader: shutdown, unload, reconnect delay, unexpected errors."""
from __future__ import annotations

import asyncio
from unittest.mock import patch

import pytest

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant

from custom_components.hargassner_hk import telnet
from custom_components.hargassner_hk.const import CONF_DAQ_XML, CONF_USE_CLOUD, DOMAIN
from custom_components.hargassner_hk.daq import parse_daq_xml
from custom_components.hargassner_hk.telnet import HargassnerTelnet

from .conftest import DAQ_XML, FakeBoiler, MockConfigEntry


async def _setup(hass: HomeAssistant, boiler: FakeBoiler) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={CONF_HOST: boiler.host, CONF_PORT: boiler.port, CONF_DAQ_XML: DAQ_XML, CONF_USE_CLOUD: False},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    return entry


def _start(client: HargassnerTelnet) -> None:
    client.start(lambda coro, name: asyncio.create_task(coro, name=name))


async def test_task_ends_on_shutdown(hass: HomeAssistant, fake_boiler: FakeBoiler) -> None:
    """HA does not unload entries on stop, so it has to know the task to cancel it."""
    entry = await _setup(hass, fake_boiler)
    client = entry.runtime_data.local.client
    task = client._task
    assert not task.done()
    await hass.async_stop(force=True)
    assert task.cancelled()
    assert not client.connected


async def test_task_ends_on_unload(hass: HomeAssistant, fake_boiler: FakeBoiler) -> None:
    entry = await _setup(hass, fake_boiler)
    task = entry.runtime_data.local.client._task
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert task.cancelled()


async def test_reconnect_delay_starts_over_after_a_working_connection() -> None:
    client = HargassnerTelnet("boiler", 23, parse_daq_xml(DAQ_XML))
    # Fails twice, then connects and drops, four times in a row
    outcomes = [False, False, True, True, True, True]
    delays: list[float] = []

    async def read_stream() -> None:
        client.connected = outcomes[len(delays)]
        raise ConnectionError("gone")

    async def sleep(delay: float) -> None:
        delays.append(delay)
        if len(delays) == len(outcomes):
            raise asyncio.CancelledError

    with (
        patch.object(client, "_read_stream", read_stream),
        patch.object(telnet.asyncio, "sleep", sleep),
        pytest.raises(asyncio.CancelledError),
    ):
        await client._run()
    assert delays == [5, 10, 5, 5, 5, 5]


async def test_reader_survives_unexpected_errors(
    fake_boiler: FakeBoiler, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr(telnet, "RECONNECT_MIN_DELAY", 0.05)
    calls = 0

    def on_frame(_frame) -> None:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise KeyError("bug")

    client = HargassnerTelnet(fake_boiler.host, fake_boiler.port, parse_daq_xml(DAQ_XML), on_frame=on_frame)
    _start(client)
    try:
        async with asyncio.timeout(5):
            while calls < 3:
                await asyncio.sleep(0.02)
    finally:
        await client.stop()
    assert fake_boiler.connections == 2
    assert "Unexpected error while reading" in caplog.text
    await client.stop()  # stopping twice is harmless
