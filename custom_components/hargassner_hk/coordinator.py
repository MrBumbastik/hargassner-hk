"""Coordinators for the local stream and the cloud API."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
import logging
import time
from typing import TYPE_CHECKING, Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError, ServiceValidationError
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .cloud import CloudAuthError, CloudError, HargassnerCloud
from .const import (
    CONF_ALLOW_CLOUD_WRITE,
    CONF_ROOM_SENSORS,
    DEFAULT_ALLOW_CLOUD_WRITE,
    DOMAIN,
    FRAME_STALE_AFTER,
    MISMATCH_MIN_STREAK,
)
from .daq import Frame
from .fuel import FuelTracker
from .rooms import RoomSensors
from .runtime import RuntimeTracker, effective_output, is_wood_chip
from .telnet import HargassnerTelnet

if TYPE_CHECKING:
    from . import HargassnerHKConfigEntry

_LOGGER = logging.getLogger(__name__)

STORAGE_VERSION = 1
STORAGE_SAVE_DELAY = 60


def fuel_store(hass: HomeAssistant, entry_id: str) -> Store[dict[str, Any]]:
    """Persistent storage for the fuel tracker."""
    return Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry_id}.fuel")


def runtime_store(hass: HomeAssistant, entry_id: str) -> Store[dict[str, Any]]:
    """Persistent storage for the operating hours."""
    return Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry_id}.runtime")


class LocalCoordinator(DataUpdateCoordinator[Frame]):
    """Publishes the newest frame from the telnet stream at a fixed rate.

    The boiler sends a frame every second. Writing every frame to the recorder
    would bloat the database, so entities update at the configured interval.
    """

    config_entry: HargassnerHKConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: HargassnerHKConfigEntry,
        client: HargassnerTelnet,
        fuel: FuelTracker,
        store: Store[dict[str, Any]],
        power_key: str | None,
        interval: int,
        runtime: RuntimeTracker,
        runtime_storage: Store[dict[str, Any]],
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} local {client.host}",
            update_interval=timedelta(seconds=interval),
        )
        self.client = client
        self.fuel = fuel
        self.power_key = power_key
        self._store = store
        self.runtime = runtime
        self._runtime_store = runtime_storage
        self._last_save = time.monotonic()
        self._fuel_changed = False
        self._reload_requested = False
        self.rooms = RoomSensors((ch.key for ch in client.fmt.analog), entry.data.get(CONF_ROOM_SENSORS, ()))
        self._wood_chip = is_wood_chip({ch.key for ch in client.fmt.digital})

    def save_fuel(self) -> None:
        # Store.async_delay_save re-arms its timer on every call, so calling it each
        # update tick would postpone the write forever. Schedule at most once per delay.
        now = time.monotonic()
        if now - self._last_save >= STORAGE_SAVE_DELAY:
            self._last_save = now
            if self._fuel_changed:
                self._fuel_changed = False
                self._store.async_delay_save(self.fuel.as_dict, 1)
            if self.runtime.changed:
                self.runtime.changed = False
                self._runtime_store.async_delay_save(self.runtime.as_dict, 1)

    async def async_save_fuel_now(self) -> None:
        await self._store.async_save(self.fuel.as_dict())
        await self._runtime_store.async_save(self.runtime.as_dict())

    async def _async_update_data(self) -> Frame:
        frame = self.client.latest
        now = dt_util.now()
        if frame is None or (dt_util.utcnow() - frame.received).total_seconds() > FRAME_STALE_AFTER:
            self.fuel.add_sample(None, now)
            if self.client.rejected_streak >= MISMATCH_MIN_STREAK and not self._reload_requested:
                # The stream layout changed while running. Setup adapts the template or,
                # if nothing fits, raises the repair issue.
                self._reload_requested = True
                _LOGGER.warning(
                    "Boiler now sends %s values instead of %s, reloading to adapt",
                    self.client.last_rejected_length,
                    self.client.fmt.expected_length,
                )
                self.hass.config_entries.async_schedule_reload(self.config_entry.entry_id)
            reason = self.client.last_error or "no valid data"
            if self.client.last_rejected_length is not None and self.client.frames_received == 0:
                reason = (
                    f"data has {self.client.last_rejected_length} values, "
                    f"template expects {self.client.fmt.expected_length}"
                )
            raise UpdateFailed(f"No current data from boiler: {reason}")

        power = effective_output(frame, self.power_key, self._wood_chip) if self.power_key else None
        caught_up = self.fuel.caught_up_kwh
        if self.fuel.add_sample(power, now, self.runtime.confirmed_feed_counter):
            self._fuel_changed = True
        if (missed := self.fuel.caught_up_kwh - caught_up) > 0:
            _LOGGER.info("Added %.1f kWh produced while there was no data from the boiler", missed)
        if self.rooms.update(frame):
            # Happens once per circuit. Changing entry.data does not reload the entry.
            self.hass.config_entries.async_update_entry(
                self.config_entry,
                data={**self.config_entry.data, CONF_ROOM_SENSORS: sorted(self.rooms.detected)},
            )
        self.save_fuel()  # throttled to once a minute; writes only what changed
        return frame


@dataclass
class CloudData:
    """Cloud widgets keyed by a stable widget id."""

    widgets: dict[str, dict[str, Any]]
    online: bool


class CloudCoordinator(DataUpdateCoordinator[CloudData]):
    """Polls the Hargassner cloud for writable parameters."""

    config_entry: HargassnerHKConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: HargassnerHKConfigEntry,
        api: HargassnerCloud,
        installation_id: str,
        interval: int,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} cloud {installation_id}",
            update_interval=timedelta(seconds=interval),
        )
        self.api = api
        self.installation_id = installation_id

    @property
    def allow_write(self) -> bool:
        """Read live from the options, so toggling needs no reload and can't go stale."""
        return bool(self.config_entry.options.get(CONF_ALLOW_CLOUD_WRITE, DEFAULT_ALLOW_CLOUD_WRITE))

    def _check_write_allowed(self) -> None:
        # Every write to the boiler goes through here (numbers, selects, climate, buttons).
        if not self.allow_write:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="cloud_write_disabled")

    async def _async_update_data(self) -> CloudData:
        try:
            await self.api.ensure_token()
            widgets, meta = await self.api.get_widgets(self.installation_id)
        except CloudAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except CloudError as err:
            raise UpdateFailed(str(err)) from err

        result: dict[str, dict[str, Any]] = {}
        for widget in widgets:
            widget_type = str(widget.get("widget", "UNKNOWN"))
            number = str(widget.get("number", "") or "")
            values = widget.get("values") if isinstance(widget.get("values"), dict) else {}
            parameters = widget.get("parameters") if isinstance(widget.get("parameters"), dict) else {}
            # Stable id: type + number, independent of the user-editable name
            widget_id = f"{widget_type}_{number}".lower().rstrip("_")
            if widget_id in result:
                # "_dup" cannot collide with a real "<type>_<number>" id
                n = 2
                while f"{widget_id}_dup{n}" in result:
                    n += 1
                widget_id = f"{widget_id}_dup{n}"
            result[widget_id] = {
                "type": widget_type,
                "number": number,
                "name": values.get("name") or widget_type.replace("_", " ").title(),
                "values": values,
                "parameters": {k: v for k, v in parameters.items() if isinstance(v, dict)},
                "actions": {
                    k: v["resource"]
                    for k, v in (widget.get("actions") or {}).items()
                    if isinstance(v, dict) and v.get("resource")
                },
            }
        return CloudData(widgets=result, online=bool(meta.get("online_state", True)))

    async def async_set_value(self, resource: str, value: Any) -> None:
        self._check_write_allowed()
        try:
            await self.api.set_value(resource, value)
        except CloudError as err:
            raise HomeAssistantError(f"Hargassner cloud rejected the value: {err}") from err
        await self.async_request_refresh()

    async def async_post_action(self, resource: str) -> None:
        self._check_write_allowed()
        try:
            await self.api.post_action(resource)
        except CloudError as err:
            raise HomeAssistantError(f"Hargassner cloud rejected the action: {err}") from err
        await self.async_request_refresh()
