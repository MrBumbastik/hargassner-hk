"""Heat, fuel consumption and storage model for wood chips.

The Eco-HK does not report how much fuel it burns, so the integration
estimates it from the burner output:

    heat [kWh] = ∫ output [%] / 100 × nominal power [kW] dt
    fuel [kg]  = heat / (calorific value [kWh/kg] × efficiency)
    fuel [SRM] = fuel [kg] / bulk density [kg/SRM]

While Home Assistant or the connection is down the boiler keeps burning. Its own feed
screw counter (minutes) keeps running too, so the missed heat is added afterwards:

    missed heat = missed feed minutes × heat per feed minute (learned while connected)

The storage level (SRM) is set by the user after each delivery and is reduced
by the estimated consumption. Calibrate the calorific value with real
deliveries: if the store empties earlier than predicted, lower it.

This module has no Home Assistant dependency.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

MAX_SAMPLE_GAP = timedelta(minutes=5)  # longer gaps (connection lost) are not integrated
HISTORY_DAYS = 30
AVERAGE_DAYS = 7
LEARN_MIN_FEED = 30.0  # feed minutes needed before a gap is filled (less than one burn)
LEARN_MAX_FEED = 3000.0  # then older data is halved, so the ratio follows fuel and season
FEED_TOLERANCE = 2.0  # min, clock/rounding tolerance of the plausibility check
REFERENCE_SAVE_INTERVAL = timedelta(minutes=15)  # keeps the stored start of a gap recent


def _parse_time(value: Any) -> datetime | None:
    try:
        return datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None


@dataclass(frozen=True)
class FuelSettings:
    """User-configurable fuel parameters."""

    nominal_power_kw: float
    calorific_value_kwh_per_kg: float
    bulk_density_kg_per_srm: float
    efficiency: float  # 0..1

    @property
    def kg_per_kwh(self) -> float:
        return 1.0 / (self.calorific_value_kwh_per_kg * self.efficiency)


class FuelTracker:
    """Integrates burner output into heat and fuel figures."""

    def __init__(self, settings: FuelSettings, stored: dict[str, Any] | None = None) -> None:
        self.settings = settings
        stored = stored or {}
        self.heat_kwh: float = float(stored.get("heat_kwh", 0.0))
        self.fuel_kg: float = float(stored.get("fuel_kg", 0.0))
        storage = stored.get("storage_kg")
        self.storage_kg: float | None = None if storage is None else float(storage)
        self.daily_kg: dict[str, float] = {
            str(k): float(v) for k, v in (stored.get("daily_kg") or {}).items()
        }
        self._last_time: datetime | None = None
        self._last_power: float | None = None
        # Boiler's feed screw counter up to which heat has been counted, and when that was.
        # Stored together with the totals, so both always describe the same moment.
        feed = stored.get("feed_min")
        self.feed_min: float | None = None if feed is None else float(feed)
        self.feed_time: datetime | None = _parse_time(stored.get("feed_time"))
        self._reference_saved = self.feed_time
        self._gap = True  # time without samples that is not caught up yet
        # Learned ratio, independent of the nominal power: full-load minutes per feed minute
        self.learned_feed: float = float(stored.get("learned_feed", 0.0))
        self.learned_load: float = float(stored.get("learned_load", 0.0))
        self.caught_up_kwh: float = float(stored.get("caught_up_kwh", 0.0))  # share of heat_kwh, diagnostics

    # -- persistence -------------------------------------------------------

    def as_dict(self) -> dict[str, Any]:
        return {
            "heat_kwh": round(self.heat_kwh, 4),
            "fuel_kg": round(self.fuel_kg, 4),
            "storage_kg": None if self.storage_kg is None else round(self.storage_kg, 3),
            "daily_kg": {k: round(v, 3) for k, v in self.daily_kg.items()},
            "feed_min": self.feed_min,
            "feed_time": None if self.feed_time is None else self.feed_time.isoformat(),
            "learned_feed": round(self.learned_feed, 2),
            "learned_load": round(self.learned_load, 2),
            "caught_up_kwh": round(self.caught_up_kwh, 4),
        }

    # -- integration -------------------------------------------------------

    def add_sample(self, output_percent: float | None, now: datetime, feed_min: float | None = None) -> bool:
        """Add a burner output sample. Returns True if there is something new to store.

        feed_min is the boiler's feed screw counter, if the template has it.
        """
        if output_percent is None:
            self._last_time = None
            self._last_power = None
            return False

        power_kw = max(0.0, min(float(output_percent), 100.0)) / 100.0 * self.settings.nominal_power_kw
        last_time, last_power = self._last_time, self._last_power
        self._last_time, self._last_power = now, power_kw
        elapsed = None if last_time is None else now - last_time
        gap = last_power is None or elapsed is None or elapsed <= timedelta(0) or elapsed > MAX_SAMPLE_GAP
        self._gap = self._gap or gap
        changed = False
        if self._gap and feed_min is not None:  # may come a few samples late (garbled counter value)
            changed = self._catch_up(now, feed_min)
            changed = self._set_reference(now, feed_min) or changed
            self._gap = False
        if gap:
            return changed

        # Record the day even when the boiler is idle, so idle days count in the average.
        day = now.date().isoformat()
        if day not in self.daily_kg:
            self.daily_kg[day] = 0.0
            self._prune(now.date())

        heat = (last_power + power_kw) / 2.0 * elapsed.total_seconds() / 3600.0
        self._learn(heat, feed_min)
        reference_due = self._set_reference(now, feed_min)
        if heat <= 0:
            return reference_due or changed
        self.daily_kg[day] += self._add_heat(heat)
        return True

    def _add_heat(self, heat: float) -> float:
        """Add heat to the totals. Returns the fuel in kg."""
        fuel = heat * self.settings.kg_per_kwh
        self.heat_kwh += heat
        self.fuel_kg += fuel
        if self.storage_kg is not None:
            self.storage_kg = max(0.0, self.storage_kg - fuel)
        return fuel

    # -- gaps --------------------------------------------------------------

    def _set_reference(self, now: datetime, feed_min: float | None) -> bool:
        """Remember up to where heat is counted. Returns True if this should be stored."""
        if feed_min is None:
            return False
        self.feed_min, self.feed_time = feed_min, now
        if self._reference_saved is None or abs(now - self._reference_saved) >= REFERENCE_SAVE_INTERVAL:
            self._reference_saved = now
            return True
        return False

    def _learn(self, heat: float, feed_min: float | None) -> None:
        if feed_min is None or self.feed_min is None or self.feed_time is None:
            return
        feed = feed_min - self.feed_min
        if self.settings.nominal_power_kw <= 0 or not 0 <= feed <= MAX_SAMPLE_GAP.total_seconds() / 60:
            return  # counter reset or garbled value
        self.learned_feed += feed
        self.learned_load += heat / self.settings.nominal_power_kw * 60.0
        if self.learned_feed > LEARN_MAX_FEED:
            self.learned_feed /= 2
            self.learned_load /= 2

    def _catch_up(self, now: datetime, feed_min: float | None) -> bool:
        """Add the heat produced since the last counted sample (restart, connection lost)."""
        if feed_min is None or self.feed_min is None or self.feed_time is None:
            return False
        start = self.feed_time if now.tzinfo is None else self.feed_time.astimezone(now.tzinfo)
        minutes = (now - start).total_seconds() / 60.0
        missed = feed_min - self.feed_min
        # Counter reset / replaced controller / garbled line: the screw cannot run longer than the gap
        if minutes <= 0 or not 0 <= missed <= minutes + FEED_TOLERANCE:
            return False
        if missed > 0 and self.learned_feed < LEARN_MIN_FEED:
            return False

        heat = 0.0
        if missed > 0:
            heat = missed * self.learned_load / self.learned_feed / 60.0 * self.settings.nominal_power_kw
        fuel = self._add_heat(heat)
        self.caught_up_kwh += heat
        # When exactly it burned is unknown: spread over the days of the gap by duration.
        # Days without any feed are recorded as 0, so they count in the average.
        day_start = start
        while day_start < now:
            midnight = datetime.combine(day_start.date() + timedelta(days=1), datetime.min.time(), now.tzinfo)
            day_end = min(midnight, now)
            day = day_start.date().isoformat()
            share = (day_end - day_start).total_seconds() / 60.0 / minutes
            self.daily_kg[day] = self.daily_kg.get(day, 0.0) + fuel * share
            day_start = day_end
        self._prune(now.date())
        return True

    def _prune(self, today: date) -> None:
        cutoff = (today - timedelta(days=HISTORY_DAYS)).isoformat()
        for day in [d for d in self.daily_kg if d < cutoff]:
            del self.daily_kg[day]

    # -- storage -----------------------------------------------------------

    @property
    def storage_srm(self) -> float | None:
        if self.storage_kg is None:
            return None
        return self.storage_kg / self.settings.bulk_density_kg_per_srm

    def set_storage_srm(self, srm: float) -> None:
        self.storage_kg = max(0.0, srm) * self.settings.bulk_density_kg_per_srm

    def refill_srm(self, srm: float) -> None:
        self.storage_kg = (self.storage_kg or 0.0) + max(0.0, srm) * self.settings.bulk_density_kg_per_srm

    # -- statistics --------------------------------------------------------

    @property
    def fuel_srm(self) -> float:
        return self.fuel_kg / self.settings.bulk_density_kg_per_srm

    def consumption_today_kg(self, today: date) -> float:
        return self.daily_kg.get(today.isoformat(), 0.0)

    def average_daily_kg(self, today: date, days: int = AVERAGE_DAYS) -> float | None:
        """Average consumption over the last completed days that have data."""
        window = [(today - timedelta(days=i)).isoformat() for i in range(1, days + 1)]
        values = [self.daily_kg[d] for d in window if d in self.daily_kg]
        if not values:
            return None
        return sum(values) / len(values)

    def days_remaining(self, today: date) -> float | None:
        avg = self.average_daily_kg(today)
        if self.storage_kg is None or not avg:
            return None
        return self.storage_kg / avg
