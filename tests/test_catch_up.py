"""Gaps (Home Assistant stopped, connection lost): fill in from the boiler's feed screw counter."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from .conftest import MockConfigEntry

from custom_components.hargassner_hk.const import CONF_DAQ_XML, CONF_STREAM_EXTRAS, CONF_USE_CLOUD, DOMAIN
from custom_components.hargassner_hk.coordinator import fuel_store, runtime_store
from custom_components.hargassner_hk.daq import Frame
from custom_components.hargassner_hk.fuel import FuelSettings, FuelTracker
from custom_components.hargassner_hk.runtime import COUNTERS, RuntimeTracker

from .conftest import FakeBoiler
from .test_runtime import EXTRAS, LIVE_LINE, NO_STORAGE, Clock

SETTINGS = FuelSettings(
    nominal_power_kw=50.0, calorific_value_kwh_per_kg=3.4, bulk_density_kg_per_srm=210.0, efficiency=0.9
)
TZ = ZoneInfo("Europe/Berlin")
EVENING = datetime(2026, 12, 28, 21, 45, tzinfo=TZ)
LIVE_FEED = 240617.2  # BSZ_ES_PEL in the recorded line


def _burn(tracker: FuelTracker, start: datetime, feed: float, minutes: int = 120) -> tuple[datetime, float]:
    """Full output, feed screw running half of the time -> 50 kWh per 30 feed minutes."""
    now = start
    for i in range(minutes + 1):
        now = start + timedelta(minutes=i)
        tracker.add_sample(100.0, now, feed + i * 0.5)
    return now, feed + minutes * 0.5


def test_night_without_home_assistant_is_added() -> None:
    tracker = FuelTracker(SETTINGS)
    tracker.set_storage_srm(10)
    stop, feed = _burn(tracker, EVENING, 1000.0)  # 21:45-23:45, 100 kWh, 60 feed minutes
    assert tracker.heat_kwh == pytest.approx(100)
    storage = tracker.storage_kg
    evening_kg = tracker.daily_kg["2026-12-28"]

    restarted = FuelTracker(SETTINGS, tracker.as_dict())
    start = stop + timedelta(hours=6, minutes=15)  # 06:00; the boiler fed another 90 minutes
    assert restarted.add_sample(0.0, start, feed + 90)
    assert restarted.heat_kwh == pytest.approx(250, rel=1e-3)
    assert restarted.caught_up_kwh == pytest.approx(150, rel=1e-3)
    missed_kg = 150 * SETTINGS.kg_per_kwh
    assert restarted.storage_kg == pytest.approx(storage - missed_kg, rel=1e-3)
    # 15 min of the gap before midnight, 6 h after
    assert restarted.daily_kg["2026-12-28"] - evening_kg == pytest.approx(missed_kg * 0.25 / 6.25, rel=1e-2)
    assert restarted.daily_kg["2026-12-29"] == pytest.approx(missed_kg * 6 / 6.25, rel=1e-2)
    # Counted once only, also over another restart
    restarted.add_sample(0.0, start + timedelta(seconds=10), feed + 90)
    again = FuelTracker(SETTINGS, restarted.as_dict())
    again.add_sample(0.0, start + timedelta(minutes=10), feed + 90)
    assert again.heat_kwh == pytest.approx(250, rel=1e-3)


def test_connection_loss_while_running_is_added() -> None:
    tracker = FuelTracker(SETTINGS)
    stop, feed = _burn(tracker, EVENING, 1000.0)
    tracker.add_sample(None, stop + timedelta(minutes=2))
    tracker.add_sample(100.0, stop + timedelta(hours=1), feed + 30)
    assert tracker.heat_kwh == pytest.approx(150, rel=1e-3)


def test_nominal_power_change_applies_to_the_gap() -> None:
    tracker = FuelTracker(SETTINGS)
    stop, feed = _burn(tracker, EVENING, 1000.0)
    smaller = FuelSettings(25.0, 3.4, 210.0, 0.9)
    restarted = FuelTracker(smaller, tracker.as_dict())
    restarted.add_sample(0.0, stop + timedelta(hours=1), feed + 30)
    assert restarted.caught_up_kwh == pytest.approx(25, rel=1e-3)


@pytest.mark.parametrize("delta", [-500.0, 61.0 + 2.0, 100000.0])
def test_implausible_counter_adds_nothing(delta: float) -> None:
    """Counter reset, or more feed minutes than the gap is long."""
    tracker = FuelTracker(SETTINGS)
    stop, feed = _burn(tracker, EVENING, 1000.0)
    tracker.add_sample(None, stop)
    tracker.add_sample(0.0, stop + timedelta(hours=1), feed + delta)
    assert tracker.heat_kwh == pytest.approx(100)
    assert tracker.feed_min == feed + delta  # continues from the new value


def test_nothing_is_added_without_a_basis() -> None:
    # Update from a version without the counter reference
    tracker = FuelTracker(SETTINGS, {"heat_kwh": 500.0, "fuel_kg": 160.0})
    tracker.add_sample(0.0, EVENING, 5000.0)
    assert tracker.heat_kwh == 500
    # Reference known, but the ratio is not learned yet
    tracker.add_sample(None, EVENING)
    tracker.add_sample(0.0, EVENING + timedelta(hours=2), 5030.0)
    assert tracker.heat_kwh == 500
    # Template without the counter: as before
    plain = FuelTracker(SETTINGS)
    plain.add_sample(100.0, EVENING)
    plain.add_sample(100.0, EVENING + timedelta(hours=2))
    assert plain.heat_kwh == 0


def test_idle_gap_counts_as_zero_days() -> None:
    tracker = FuelTracker(SETTINGS)
    stop, feed = _burn(tracker, EVENING, 1000.0)
    tracker.add_sample(None, stop)
    tracker.add_sample(0.0, stop + timedelta(days=2), feed)
    assert tracker.daily_kg["2026-12-29"] == 0
    assert tracker.heat_kwh == pytest.approx(100)


def test_reference_is_stored_regularly_while_idle() -> None:
    """A hard stop must not leave an old start of the gap (wrong split over the days)."""
    tracker = FuelTracker(SETTINGS)
    results = [tracker.add_sample(0.0, EVENING + timedelta(minutes=i), 1000.0) for i in range(61)]
    assert sum(results) == 5  # first one, then every 15 minutes


def test_ratio_follows_recent_data() -> None:
    tracker = FuelTracker(SETTINGS, {"learned_feed": 2990.0, "learned_load": 5980.0})
    _burn(tracker, EVENING, 1000.0)
    assert tracker.learned_feed < 1600
    assert tracker.learned_load / tracker.learned_feed == pytest.approx(2.0, rel=1e-3)


def _frame(feed: float, received: datetime, run: bool = False) -> Frame:
    return Frame(analog={"zk": 1.0, "sz": 0.0, "bsz_es_pel": feed}, digital={"es_run": run}, received=received)


def test_feed_screw_hours_are_exact_over_a_restart() -> None:
    clock = Clock()
    now = datetime(2026, 12, 28, 22, 45, tzinfo=timezone.utc)
    rt = RuntimeTracker(COUNTERS, clock=clock)
    for i in range(61):
        clock.t = float(i)
        rt.add_frame(_frame(1000.0 + i / 60, now + timedelta(seconds=i), run=True))
    restarted = RuntimeTracker(COUNTERS, rt.as_dict(), clock=clock)
    later = now + timedelta(hours=6)
    restarted.add_frame(_frame(1091.0, later))
    assert restarted.seconds["feed_screw"] == pytest.approx(91 * 60, abs=1)
    assert restarted.seconds["burner"] == 0  # only the feed screw has a boiler counter
    clock.t += 1
    restarted.add_frame(_frame(1091.0, later + timedelta(seconds=1)))
    assert restarted.seconds["feed_screw"] == pytest.approx(91 * 60, abs=1)  # once only
    for jump in (-50.0, 5000.0):  # reset / garbled
        other = RuntimeTracker(COUNTERS, rt.as_dict(), clock=clock)
        other.add_frame(_frame(1001.0 + jump, later))
        assert other.seconds["feed_screw"] == pytest.approx(60, abs=1)


async def test_restart_end_to_end(hass: HomeAssistant, fake_boiler: FakeBoiler) -> None:
    """Stored totals + a boiler counter that kept running while Home Assistant was off."""
    fake_boiler.line = LIVE_LINE
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={CONF_HOST: fake_boiler.host, CONF_PORT: fake_boiler.port, CONF_DAQ_XML: NO_STORAGE,
              CONF_STREAM_EXTRAS: EXTRAS, CONF_USE_CLOUD: False},
        options={"nominal_power": 50},
    )
    entry.add_to_hass(hass)
    stopped = (dt_util.utcnow() - timedelta(hours=6)).isoformat()
    await fuel_store(hass, entry.entry_id).async_save({
        "heat_kwh": 1000.0, "fuel_kg": 326.8, "storage_kg": 2000.0, "daily_kg": {},
        "feed_min": LIVE_FEED - 90, "feed_time": stopped, "learned_feed": 60.0, "learned_load": 72.0,
    })
    await runtime_store(hass, entry.entry_id).async_save({
        "profile": "wood_chip_v1", "seconds": {"feed_screw": 3600.0}, "offsets": {},
        "feed_min": LIVE_FEED - 90, "feed_time": stopped,
    })
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    local = entry.runtime_data.local
    assert local.fuel.heat_kwh == pytest.approx(1090, abs=0.1)  # 90 min × 1.2 full-load min × 50 kW
    assert local.fuel.storage_kg < 2000
    assert local.runtime.hours("feed_screw") == pytest.approx(2.5, abs=0.01)
    assert await hass.config_entries.async_unload(entry.entry_id)
    stored = await fuel_store(hass, entry.entry_id).async_load()
    assert stored["feed_min"] == LIVE_FEED
