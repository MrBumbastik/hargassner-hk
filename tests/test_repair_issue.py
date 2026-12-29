"""Repair issue when the boiler stream no longer fits the DAQ template."""
from __future__ import annotations

import asyncio
from datetime import timedelta
import json
from pathlib import Path

import pytest

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util

import custom_components.hargassner_hk as integration
from custom_components.hargassner_hk.const import CONF_DAQ_XML, CONF_USE_CLOUD, DOMAIN

from .conftest import DAQ_XML, PM_LINE, FakeBoiler, MockConfigEntry, async_fire_time_changed
from .test_builtin_templates import EXTRAS, _line_with_storage, load_builtin_templates
from .test_runtime import LIVE_LINE


@pytest.fixture(autouse=True)
def short_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(integration, "FIRST_FRAME_TIMEOUT", 0.5)


def _entry(hass: HomeAssistant, boiler: FakeBoiler, **data) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Eco-HK",
        data={CONF_HOST: boiler.host, CONF_PORT: boiler.port, CONF_USE_CLOUD: False, CONF_DAQ_XML: DAQ_XML, **data},
    )
    entry.add_to_hass(hass)
    return entry


def _issue(hass: HomeAssistant, entry: MockConfigEntry) -> ir.IssueEntry | None:
    return ir.async_get(hass).async_get_issue(DOMAIN, f"template_mismatch_{entry.entry_id}")


async def test_issue_is_raised_and_cleared(hass: HomeAssistant, fake_boiler: FakeBoiler) -> None:
    fake_boiler.line = PM_LINE + " 0000"
    entry = _entry(hass, fake_boiler)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY
    issue = _issue(hass, entry)
    assert issue is not None
    assert issue.translation_placeholders == {"title": "Eco-HK", "received": "16", "expected": "15"}

    fake_boiler.line = PM_LINE  # setting changed back, or template replaced
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert _issue(hass, entry) is None


async def test_no_issue_when_boiler_is_unreachable(hass: HomeAssistant, fake_boiler: FakeBoiler) -> None:
    entry = _entry(hass, fake_boiler)
    await fake_boiler.stop()
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert _issue(hass, entry) is None


async def test_issue_is_removed_with_the_entry(hass: HomeAssistant, fake_boiler: FakeBoiler) -> None:
    fake_boiler.line = PM_LINE + " 0000"
    entry = _entry(hass, fake_boiler)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert _issue(hass, entry) is not None
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert _issue(hass, entry) is None


async def _change_layout_while_running(hass: HomeAssistant, entry: MockConfigEntry, boiler: FakeBoiler, line: str) -> None:
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    client = entry.runtime_data.local.client
    boiler.line = line
    for _ in range(60):
        if client.rejected_streak >= 3:
            break
        await asyncio.sleep(0.05)
    client.latest.received -= timedelta(minutes=5)  # last valid frame is stale by now
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=11))
    await hass.async_block_till_done()


async def test_change_while_running_raises_issue(hass: HomeAssistant, fake_boiler: FakeBoiler) -> None:
    entry = _entry(hass, fake_boiler)
    await _change_layout_while_running(hass, entry, fake_boiler, PM_LINE + " 0000")
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert _issue(hass, entry) is not None


async def test_change_while_running_adapts_without_issue(hass: HomeAssistant, fake_boiler: FakeBoiler) -> None:
    """Storage calculation switched on at the boiler: a shipped template fits, nothing for the user to do."""
    templates = {t.name: t for t in await hass.async_add_executor_job(load_builtin_templates)}
    fake_boiler.line = LIVE_LINE
    entry = _entry(
        hass, fake_boiler, daq_xml=templates["Eco-HK V30.0HAR.f"].xml, stream_extras=EXTRAS,
        template_source="builtin:Eco-HK V30.0HAR.f",
    )
    await _change_layout_while_running(hass, entry, fake_boiler, _line_with_storage())
    assert entry.data["template_source"] == "builtin:Eco-HK V30.0HAR.f (Lagerbestand)"
    assert _issue(hass, entry) is None


async def test_connection_loss_does_not_reload(hass: HomeAssistant, fake_boiler: FakeBoiler) -> None:
    entry = _entry(hass, fake_boiler)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    data = entry.runtime_data
    await fake_boiler.stop()
    data.local.client.latest.received -= timedelta(minutes=5)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=11))
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert entry.runtime_data is data
    assert _issue(hass, entry) is None


def test_issue_texts_use_known_placeholders() -> None:
    base = Path(integration.__file__).parent
    for name in ("strings.json", "translations/en.json", "translations/de.json"):
        text = json.loads((base / name).read_text(encoding="utf-8"))["issues"]["template_mismatch"]
        assert "{title}" in text["title"]
        text["title"].format(title="x")
        assert "3" in text["description"].format(received="3", expected="4")
