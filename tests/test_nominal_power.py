"""Nominal power without the cloud: from a whole DAQ file, or asked during setup."""
from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from homeassistant import config_entries
from homeassistant.const import CONF_EMAIL, CONF_HOST, CONF_NAME, CONF_PASSWORD, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.hargassner_hk.config_flow import model_from_daq
from custom_components.hargassner_hk.const import CONF_DAQ_XML, CONF_MODEL, CONF_USE_CLOUD, DOMAIN

from .conftest import DAQ_XML, FakeBoiler, MockConfigEntry

DAQ_FILE = DAQ_XML + "\r\nSN=1;KT=Eco-HK 50;HEIZUNG=6774\r\n\x01\x02KT=\x03"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (DAQ_FILE, ("Eco-HK 50", 50.0)),
        ("KT = Eco-HK 120 kW\n", ("Eco-HK 120 kW", 120.0)),
        ("KT=Eco-HK\n", (None, None)),  # no power in the name
        ("XKT=Eco-HK 50", (None, None)),
        ("KT=\x00\x01 50", (None, None)),
        (DAQ_XML, (None, None)),
        ("", (None, None)),
        (None, (None, None)),
    ],
)
def test_model_from_daq(text: str | None, expected: tuple) -> None:
    assert model_from_daq(text) == expected


async def _to_cloud_step(hass: HomeAssistant, boiler: FakeBoiler, daq: str) -> str:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_NAME: "Eco-HK", CONF_HOST: boiler.host, CONF_PORT: boiler.port, CONF_DAQ_XML: daq},
    )
    assert result["step_id"] == "cloud"
    return result["flow_id"]


async def test_whole_daq_file_needs_no_question(hass: HomeAssistant, fake_boiler: FakeBoiler) -> None:
    flow_id = await _to_cloud_step(hass, fake_boiler, DAQ_FILE)
    result = await hass.config_entries.flow.async_configure(flow_id, {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["options"] == {"nominal_power": 50.0}
    assert result["data"][CONF_MODEL] == "Eco-HK 50"
    await hass.async_block_till_done()
    assert result["result"].runtime_data.local.fuel.settings.nominal_power_kw == 50


async def test_cloud_without_power_in_the_model_asks(hass: HomeAssistant, fake_boiler: FakeBoiler) -> None:
    installations = [{"id": 7, "name": "Test", "devices": [{"type": "Eco-HK"}]}]
    with (
        patch("custom_components.hargassner_hk.config_flow._cloud_login", AsyncMock(return_value=(installations, None))),
        patch("custom_components.hargassner_hk.async_setup_entry", AsyncMock(return_value=True)),
    ):
        flow_id = await _to_cloud_step(hass, fake_boiler, DAQ_XML)
        result = await hass.config_entries.flow.async_configure(
            flow_id, {CONF_EMAIL: "user@example.com", CONF_PASSWORD: "x"}
        )
        assert result["step_id"] == "power"
        result = await hass.config_entries.flow.async_configure(flow_id, {"nominal_power": 40})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["options"] == {"nominal_power": 40.0}
    assert result["data"][CONF_USE_CLOUD] is True


@pytest.mark.parametrize(
    ("options", "use_cloud", "power", "model"),
    [
        ({}, False, 50.0, "Eco-HK 50"),  # never set: the 30 kW default is replaced
        ({"nominal_power": 45.0}, False, 45.0, "Eco-HK 50"),  # set by the user: kept
        ({"nominal_power": 45.0}, True, 45.0, "Eco-HK 45"),  # model from the cloud: kept
    ],
)
async def test_reconfigure_with_whole_daq_file(
    hass: HomeAssistant, fake_boiler: FakeBoiler, options: dict, use_cloud: bool, power: float, model: str
) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=fake_boiler.host,
        data={
            CONF_HOST: fake_boiler.host, CONF_PORT: fake_boiler.port, CONF_DAQ_XML: DAQ_XML,
            CONF_USE_CLOUD: use_cloud, CONF_MODEL: "Eco-HK 45" if use_cloud else "Eco-HK",
        },
        options=options,
    )
    entry.add_to_hass(hass)
    with patch("custom_components.hargassner_hk.async_setup_entry", AsyncMock(return_value=True)):
        result = await entry.start_reconfigure_flow(hass)
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "reconfigure_local"})
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {CONF_HOST: fake_boiler.host, CONF_PORT: fake_boiler.port, CONF_DAQ_XML: DAQ_FILE},
        )
        await hass.async_block_till_done()
    assert result["reason"] == "reconfigure_successful"
    assert entry.options["nominal_power"] == power
    assert entry.data[CONF_MODEL] == model
