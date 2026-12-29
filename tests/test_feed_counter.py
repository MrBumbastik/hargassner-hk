"""The boiler's feed screw counter as a running total: glitch filter and statistics."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.statistics import get_metadata, statistics_during_period
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util

from custom_components.hargassner_hk.daq import Frame
from custom_components.hargassner_hk.fuel import FuelSettings, FuelTracker
from custom_components.hargassner_hk.runtime import COUNTERS, RuntimeTracker

from .test_runtime import Clock

try:
    from pytest_homeassistant.components.recorder.common import async_wait_recording_done, do_adhoc_statistics
except ModuleNotFoundError:
    from pytest_homeassistant_custom_component.components.recorder.common import (
        async_wait_recording_done,
        do_adhoc_statistics,
    )



@pytest.fixture(autouse=True)
def auto_enable_custom_integrations() -> None:
    """Override: the shared fixture creates hass, but the recorder has to come first."""


T0 = datetime(2026, 12, 29, tzinfo=timezone.utc)


class Stream:
    """Feeds one frame per second into a tracker."""

    def __init__(self, tracker: RuntimeTracker, clock: Clock, second: float = 0) -> None:
        self.tracker, self.clock, self.second = tracker, clock, second

    def send(self, feed: float, after: float = 1) -> float | None:
        self.second += after
        self.clock.t += after
        self.tracker.add_frame(
            Frame(analog={"zk": 1.0, "bsz_es_pel": feed}, digital={}, received=T0 + timedelta(seconds=self.second))
        )
        return self.tracker.feed_counter


@pytest.fixture
def stream() -> Stream:
    clock = Clock()
    s = Stream(RuntimeTracker(COUNTERS, clock=clock), clock)
    assert s.send(1000.0) == 1000.0
    return s


@pytest.mark.parametrize("glitch", [0.0, 100.0, 999.0, 5000.0, 1000000.0])
def test_garbled_line_is_ignored(stream: Stream, glitch: float) -> None:
    assert stream.send(glitch) == 1000.0
    assert stream.tracker.confirmed_feed_counter is None
    assert stream.send(glitch * 3 + 7) == 1000.0  # different garbage does not add up
    assert stream.send(1000.1) == 1000.1
    assert stream.tracker.confirmed_feed_counter == 1000.1
    assert stream.tracker.seconds["feed_screw"] == 0


def test_real_reset_is_accepted(stream: Stream) -> None:
    assert [stream.send(v) for v in (0.0, 0.0, 0.1, 0.2)] == [1000.0, 1000.0, 0.1, 0.2]
    assert stream.tracker.seconds["feed_screw"] == 0


def test_first_line_after_restart_is_garbled(stream: Stream) -> None:
    """The gap is caught up with the first good line, not lost."""
    clock = stream.clock
    after = Stream(RuntimeTracker(COUNTERS, stream.tracker.as_dict(), clock=clock), clock, stream.second)
    assert after.send(77.0, after=6 * 3600) == 1000.0
    assert after.send(1090.0) == 1090.0
    assert after.tracker.seconds["feed_screw"] == pytest.approx(90 * 60)


def test_fuel_catches_up_with_a_late_counter_value() -> None:
    stored = {"heat_kwh": 100.0, "feed_min": 1000.0, "feed_time": T0.isoformat(), "learned_feed": 60.0, "learned_load": 60.0}
    fuel = FuelTracker(FuelSettings(60.0, 3.4, 210.0, 0.9), stored)
    start = T0 + timedelta(hours=6)
    fuel.add_sample(0.0, start, None)
    assert fuel.add_sample(0.0, start + timedelta(seconds=10), 1090.0)
    assert fuel.heat_kwh == pytest.approx(190)
    fuel.add_sample(0.0, start + timedelta(seconds=20), 1090.0)
    assert fuel.heat_kwh == pytest.approx(190)


async def test_statistics_switch_from_mean_to_sum(recorder_mock, hass: HomeAssistant) -> None:
    """Update from 1.0: Home Assistant converts the statistics itself, without a jump or a repair issue."""
    assert await async_setup_component(hass, "sensor", {})
    await async_wait_recording_done(hass)
    entity_id = "sensor.feed"
    base = {"device_class": "duration", "unit_of_measurement": "h"}
    now = dt_util.utcnow()
    start = now.replace(minute=now.minute // 5 * 5, second=0, microsecond=0)

    async def compile_at(period: datetime, value: float, state_class: str) -> None:
        hass.states.async_set(
            entity_id, str(value), {**base, "state_class": state_class},
            timestamp=(period + timedelta(seconds=10)).timestamp(),
        )
        await async_wait_recording_done(hass)
        do_adhoc_statistics(hass, start=period)
        await async_wait_recording_done(hass)

    async def metadata() -> dict:
        meta = await get_instance(hass).async_add_executor_job(
            lambda: get_metadata(hass, statistic_ids={entity_id})
        )
        return meta[entity_id][1]

    await compile_at(start - timedelta(minutes=20), 4165.0, "measurement")
    assert (await metadata())["has_sum"] is False
    await compile_at(start - timedelta(minutes=15), 4165.4, "total_increasing")
    await compile_at(start - timedelta(minutes=10), 4166.9, "total_increasing")
    assert (await metadata())["has_sum"] is True

    rows = await get_instance(hass).async_add_executor_job(
        lambda: statistics_during_period(
            hass, start - timedelta(hours=1), None, {entity_id}, "5minute", None, {"sum", "state", "mean"}
        )
    )
    sums = [r["sum"] for r in rows[entity_id] if r.get("sum") is not None]
    assert sums[0] < 1  # not the full 4165 h
    assert sums[-1] - sums[0] == pytest.approx(1.5)
    assert not [i for i in ir.async_get(hass).issues if i[0] == "sensor"]
