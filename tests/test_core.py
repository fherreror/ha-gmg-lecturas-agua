import shutil
from datetime import date
from decimal import Decimal
from unittest.mock import patch

from homeassistant import bootstrap, config_entries, loader
from homeassistant.core import HomeAssistant

from custom_components.gomez_group_metering.billing import DOMAIN
from custom_components.gomez_group_metering.models import Meter, Reading, Series


class Demo:
    account = 13

    async def _authorize(self):
        pass

    async def discover(self):
        return [
            Meter(
                "example",
                1,
                2,
                "Agua fría",
                "m³",
                False,
                date.today(),
                Decimal("2"),
                None,
            )
        ]

    async def daily(self, meter, start, end):
        return Series(
            "m³", False, (Reading(end, Decimal("2"), Decimal("0.1"), "TELELECTURA"),)
        )


async def test_setup(tmp_path):
    shutil.copytree("custom_components", tmp_path / "custom_components")
    hass = HomeAssistant(str(tmp_path))
    hass.config.skip_pip = True
    loader.async_setup(hass)
    try:
        hass.config_entries = config_entries.ConfigEntries(hass, {})
        await bootstrap.async_load_base_functionality(hass)
        flow = hass.config_entries.flow
        with (
            patch(
                "custom_components.gomez_group_metering.config_flow.async_get_clientsession"
            ),
            patch(
                "custom_components.gomez_group_metering.config_flow.Client",
                return_value=Demo(),
            ),
        ):
            r = await flow.async_init(DOMAIN, context={"source": "user"})
            r = await flow.async_configure(
                r["flow_id"], {"username": "demo", "password": "demo"}
            )
            assert r["step_id"] == "settings"
            r = await flow.async_configure(
                r["flow_id"],
                {
                    "days": 14,
                    "clock": "05:30:00",
                    "statistics": False,
                    "automatic": True,
                },
            )
            entry = r["result"]
        await hass.async_block_till_done()
        assert entry.state == config_entries.ConfigEntryState.LOADED
        assert entry.runtime_data.data
        assert len(hass.states.async_all("sensor")) >= 20
        assert len(hass.states.async_all("button")) == 2
        assert await hass.config_entries.async_unload(entry.entry_id)
    finally:
        await hass.async_stop(force=True)
