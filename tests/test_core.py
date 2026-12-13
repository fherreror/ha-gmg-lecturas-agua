import shutil
from datetime import date
from decimal import Decimal
from unittest.mock import patch

from homeassistant import bootstrap, config_entries, loader
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr

from custom_components.gomez_group_metering.billing import DOMAIN, key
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
                    "since": date.today().isoformat(),
                    "clock": "05:30:00",
                    "statistics": False,
                    "automatic": True,
                },
            )
            entry = r["result"]
            assert entry.unique_id == key(13)
        await hass.async_block_till_done()
        assert entry.state == config_entries.ConfigEntryState.LOADED
        assert entry.runtime_data.data
        assert len(hass.states.async_all("sensor")) == 21
        assert len(hass.states.async_all("button")) == 2
        c = entry.runtime_data
        from custom_components.gomez_group_metering.diagnostics import (
            async_get_config_entry_diagnostics,
        )

        diagnostics = await async_get_config_entry_diagnostics(hass, entry)
        assert set(diagnostics) == {
            "meters",
            "automatic",
            "statistics",
            "last_update_success",
        }
        import pytest
        from homeassistant.exceptions import HomeAssistantError

        with pytest.raises(HomeAssistantError):
            await c.sync(manual=True)
        with patch.object(c, "history_log") as log:
            c.state["next_allowed"] = 0
            await c.sync(full=True, manual=True)
            assert "Iniciando" in log.call_args_list[0].args[0]
            assert "desactivada" in log.call_args.args[0]
            await c.sync(full=True)
            assert "no iniciada" in log.call_args.args[0]
        devices = dr.async_get(hass)
        assert devices.async_get(c.devices[entry.unique_id]).name == "GMG"
        meter_id = c.devices[next(iter(c.data))]
        supply_id = c.devices[next(iter(c.data.values()))["group"]]
        devices.async_update_device(meter_id, name_by_user="Kitchen")
        devices.async_update_device(supply_id, name_by_user="Home")
        options = hass.config_entries.options
        r = await options.async_init(entry.entry_id)
        r = await options.async_configure(r["flow_id"], {"next_step_id": "tariff"})
        g = next(iter(c.data.values()))["group"]
        with patch(
            "custom_components.gomez_group_metering.coordinator.async_get_clientsession"
        ):
            r = await options.async_configure(
                r["flow_id"],
                {"group": g, "effective": "2024-01-01", "price": "1,55", "fixed": "6"},
            )
            await hass.async_block_till_done()
        assert entry.options["rates"][g]["2024-01-01"] == ["1.55", "6"]
        assert entry.runtime_data.values[g]["price"] == Decimal("1.55")
        assert entry.runtime_data.data == c.data
        assert devices.async_get(meter_id).name_by_user == "Kitchen"
        assert devices.async_get(supply_id).name_by_user == "Home"
        with patch(
            "custom_components.gomez_group_metering.coordinator.async_get_clientsession"
        ):
            r = await options.async_init(entry.entry_id)
            r = await options.async_configure(
                r["flow_id"], {"next_step_id": "settings"}
            )
            assert "clear_since" in r["data_schema"].schema
            await options.async_configure(
                r["flow_id"],
                {"since": entry.options["since"], "days": 90, "clear_since": True},
            )
            await hass.async_block_till_done()
        assert "since" not in entry.options and "clear_since" not in entry.options
        assert entry.options["days"] == 90
        assert entry.options["rates"][g]["2024-01-01"] == ["1.55", "6"]
        assert entry.runtime_data.data == c.data

        async def open_step(step, day=None):
            form = await options.async_init(entry.entry_id)
            form = await options.async_configure(
                form["flow_id"], {"next_step_id": step}
            )
            if day:
                form = await options.async_configure(
                    form["flow_id"], {"rate": f"{g}:{day}"}
                )
            return form

        async def submit(form, data):
            result = await options.async_configure(form["flow_id"], data)
            await hass.async_block_till_done()
            return result

        with patch(
            "custom_components.gomez_group_metering.coordinator.async_get_clientsession"
        ):
            jan, june = "2024-01-01", "2024-06-01"
            form = await open_step("edit_tariff", jan)
            assert form["data_schema"]({}) == {
                "effective": jan,
                "price": "1.55",
                "fixed": "6",
            }
            form = await submit(form, {"effective": june})
            assert form["step_id"] == "confirm_move"
            await submit(form, {"confirm": True})
            assert entry.options["rates"][g] == {june: ["1.55", "6"]}
            await submit(
                await open_step("tariff"),
                {"group": g, "effective": jan, "price": "1", "fixed": "4"},
            )
            form = await open_step("edit_tariff", jan)
            form = await submit(form, {"effective": june})
            assert form["errors"]["effective"] == "duplicate_date"
            form = await submit(form, {"effective": jan, "fixed": "-1"})
            assert form["errors"]["base"] == "invalid_rate"
            await submit(form, {"effective": jan, "price": "1,25", "fixed": "5"})
            assert entry.options["rates"][g] == {
                jan: ["1.25", "5"],
                june: ["1.55", "6"],
            }
            form = await open_step("delete_tariff", june)
            assert form["step_id"] == "confirm_tariff"
            assert (await submit(form, {"confirm": False}))["reason"] == "cancelled"
            assert len(entry.options["rates"][g]) == 2
            await submit(await open_step("delete_tariff", june), {"confirm": True})
            assert entry.runtime_data.values[g]["price"] == Decimal("1.25")
            await submit(await open_step("delete_tariff", jan), {"confirm": True})
            assert entry.options["rates"] == {}
            assert "price" not in entry.runtime_data.values[g]
            assert entry.runtime_data.data == c.data
        assert await hass.config_entries.async_unload(entry.entry_id)
    finally:
        await hass.async_stop(force=True)


async def test_history_failure():
    import asyncio
    from unittest.mock import AsyncMock, MagicMock

    import pytest
    from homeassistant.exceptions import HomeAssistantError

    from custom_components.gomez_group_metering.coordinator import Coordinator

    c = MagicMock()
    c.lock = asyncio.Lock()
    c.state = {}
    c.last_update_success = False
    c.last_exception = TimeoutError()
    c.async_refresh = AsyncMock()
    c.store.async_save = AsyncMock()
    with pytest.raises(HomeAssistantError):
        await Coordinator.sync(c, full=True, manual=True)
    assert "errores (TimeoutError)" in c.history_log.call_args.args[0]
    assert not c.full
