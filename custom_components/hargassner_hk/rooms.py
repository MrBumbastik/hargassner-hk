"""Room temperature channels (TRA_x): tell a real room sensor from the placeholder.

Without a room sensor the boiler streams exactly 20.0 °C, also for circuits that do not
exist (constant for two months on an Eco-HK 50). No status channel shows whether a sensor
is connected, so a channel counts as real once it has moved away from 20.0. The caller
stores that, so a real 20.0 °C after a restart is not mistaken for the placeholder.

This module has no Home Assistant dependency.
"""
from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
import re

from .daq import Frame

ROOM_CHANNEL = re.compile(r"^tra_?(\d+|[a-z])$")
PLACEHOLDER = 20.0
MIN_TEMP, MAX_TEMP = 0.0, 50.0  # outside: not connected (-20.0) or garbled
CONFIRMATIONS = 2  # different frames in a row, a single garbled line proves nothing


class RoomSensors:
    """Which circuits have a room sensor, and their temperatures."""

    def __init__(self, analog_keys: Iterable[str], known: Iterable[str] = ()) -> None:
        self._by_circuit = {m.group(1): key for key in analog_keys if (m := ROOM_CHANNEL.match(key))}
        self.detected: set[str] = set(known) & set(self._by_circuit.values())
        self._streak: dict[str, int] = {}
        self._last_frame: datetime | None = None

    @staticmethod
    def _plausible(frame: Frame, key: str) -> float | None:
        value = frame.analog.get(key)
        return value if isinstance(value, float) and MIN_TEMP < value < MAX_TEMP else None

    def update(self, frame: Frame) -> bool:
        """Look for room sensors in a frame. Returns True if a new one was found."""
        if frame.received == self._last_frame:
            return False
        self._last_frame = frame.received
        found = False
        for key in self._by_circuit.values():
            if key in self.detected:
                continue
            value = self._plausible(frame, key)
            self._streak[key] = 0 if value is None or value == PLACEHOLDER else self._streak.get(key, 0) + 1
            if self._streak[key] >= CONFIRMATIONS:
                self.detected.add(key)
                found = True
        return found

    def handles(self, key: str) -> bool:
        return key in self._by_circuit.values()

    def temperature(self, frame: Frame, key: str) -> float | None:
        """Measured room temperature; None without a room sensor."""
        return self._plausible(frame, key) if key in self.detected else None

    def circuit_temperature(self, frame: Frame, circuit: str) -> float | None:
        """Same, by circuit number as used in the cloud ("1", "2", ...)."""
        key = self._by_circuit.get(circuit.lower())
        return self.temperature(frame, key) if key else None
