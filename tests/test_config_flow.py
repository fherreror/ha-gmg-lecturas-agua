"""Bronze configuration recovery and setup checks with simulated accounts."""

import shutil
from datetime import date, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant import bootstrap, config_entries, loader
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady

from custom_components.gomez_group_metering.api import (
    ApiError,
    AuthError,
    PasswordExpired,
    RateLimited,
)
from custom_components.gomez_group_metering.billing import DOMAIN, key
from custom_components.gomez_group_metering.coordinator import Coordinator
from tests.test_core import Demo

BASE = "custom_components.gomez_group_metering"
LOGIN = {"username": "demo", "password": "demo"}
FUTURE = str(date.today() + timedelta(days=2))


@pytest.fixture
async def home(tmp_path):
    shutil.copytree("custom_components", tmp_path / "custom_components")
    hass = HomeAssistant(str(tmp_path))
    hass.config.skip_pip = True
    loader.async_setup(hass)
    hass.config_entries = config_entries.ConfigEntries(hass, {})
    try:
        await bootstrap.async_load_base_functionality(hass)
        with (
            patch(f"{BASE}.config_flow.async_get_clientsession"),
            patch(f"{BASE}.config_flow.Client", return_value=Demo()) as create,
        ):
            yield hass, create.return_value
    finally:
        await hass.async_stop(force=True)


async def configure(hass, client, error=None):
    flow = hass.config_entries.flow
    form = await flow.async_init(DOMAIN, context={"source": "user"})
    if error:
        exc, expected = error
        client._authorize = AsyncMock(side_effect=exc)
        if exc is None:
            client.account = None
        form = await flow.async_configure(form["flow_id"], LOGIN)
        assert form["errors"] == {"base": expected}
        assert not hass.config_entries.async_entries(DOMAIN)
        client.account = 13
        client._authorize = AsyncMock()
    form = await flow.async_configure(form["flow_id"], LOGIN)
    assert form["step_id"] == "settings"
    form = await flow.async_configure(form["flow_id"], {"since": FUTURE})
    assert form["errors"] == {"base": "invalid_date"}
    form = await flow.async_configure(form["flow_id"], {"days": 14})
    entry = form["result"]
    await hass.async_block_till_done()
    assert entry.unique_id == key(13)
    assert entry.state == config_entries.ConfigEntryState.LOADED
    assert entry.runtime_data.client is client
    assert entry.runtime_data.data
    return entry


@pytest.mark.parametrize(
    "error",
    [
        (PasswordExpired(), "expired"),
        (AuthError(), "invalid_auth"),
        (RateLimited("60"), "limited"),
        (ApiError(), "cannot_connect"),
        (None, "cannot_connect"),
    ],
)
async def test_login_recovers(home, error):
    hass, client = home
    entry = await configure(hass, client, error)
    flow = hass.config_entries.flow
    form = await flow.async_init(DOMAIN, context={"source": "user"})
    result = await flow.async_configure(form["flow_id"], LOGIN)
    assert result["reason"] == "already_configured"
    assert hass.config_entries.async_entries(DOMAIN) == [entry]


async def test_reauth_recovers(home):
    hass, client = home
    entry = await configure(hass, client)
    flow = hass.config_entries.flow
    context = {
        "source": "reauth",
        "entry_id": entry.entry_id,
        "unique_id": entry.unique_id,
    }
    form = await flow.async_init(DOMAIN, context=dict(context), data=dict(entry.data))
    client.account = 42
    result = await flow.async_configure(form["flow_id"], LOGIN)
    assert result["reason"] == "wrong_account"
    assert entry.unique_id == key(13)
    client.account = 13
    form = await flow.async_init(DOMAIN, context=dict(context), data=dict(entry.data))
    client._authorize = AsyncMock(side_effect=[AuthError(), None, None])
    form = await flow.async_configure(form["flow_id"], LOGIN)
    assert form["errors"] == {"base": "invalid_auth"}
    result = await flow.async_configure(
        form["flow_id"], {**LOGIN, "password": "updated"}
    )
    assert result["reason"] == "reauth_successful"
    await hass.async_block_till_done()
    assert entry.data["password"] == "updated"
    assert entry.unique_id == key(13)
    assert entry.state == config_entries.ConfigEntryState.LOADED


async def test_options_recover(home):
    hass, client = home
    entry = await configure(hass, client)
    options = hass.config_entries.options

    async def open_step(step):
        r = await options.async_init(entry.entry_id)
        return await options.async_configure(r["flow_id"], {"next_step_id": step})

    meter = next(iter(entry.runtime_data.data.values()))
    group = meter["group"]
    meter["water"] = False
    assert (await open_step("tariff"))["reason"] == "no_water"
    meter["water"] = True
    form = await open_step("tariff")
    valid = {"group": group, "effective": "2024-01-01", "fixed": "2", "price": "1"}
    form = await options.async_configure(form["flow_id"], {**valid, "price": "invalid"})
    assert form["errors"] == {"base": "invalid_rate"}
    await options.async_configure(form["flow_id"], valid)
    await hass.async_block_till_done()
    meter = next(iter(entry.runtime_data.data.values()))
    meter["water"] = False
    assert (await open_step("edit_tariff"))["reason"] == "no_water"
    meter["water"] = True
    form = await open_step("delete_tariff")
    form = await options.async_configure(
        form["flow_id"], {"rate": group + ":2024-01-01"}
    )
    meter["water"] = False
    result = await options.async_configure(form["flow_id"], {"confirm": True})
    assert result["reason"] == "changed"
    meter["water"] = True
    assert entry.options["rates"][group] == {"2024-01-01": ["1", "2"]}
    form = await open_step("settings")
    form = await options.async_configure(form["flow_id"], {"since": FUTURE})
    assert form["errors"] == {"base": "invalid_date"}
    await options.async_configure(form["flow_id"], {"groups": [group]})
    await hass.async_block_till_done()
    form = await open_step("settings")
    assert form["data_schema"]({})["groups"] == [group]
    await options.async_configure(form["flow_id"], {"groups": []})
    await hass.async_block_till_done()
    assert not entry.options["groups"]
    assert entry.runtime_data.client is client


@pytest.mark.parametrize(
    "exc,account,expected",
    [
        (AuthError(), 13, ConfigEntryAuthFailed),
        (PasswordExpired(), 13, ConfigEntryAuthFailed),
        (TimeoutError(), 13, ConfigEntryNotReady),
        (ApiError(), 13, ConfigEntryNotReady),
        (None, None, ConfigEntryNotReady),
        (None, 99, ConfigEntryAuthFailed),
    ],
)
async def test_setup_errors(exc, account, expected):
    c = MagicMock()
    c.state = {}
    c.entry.unique_id = key(13)
    c.client.account = account
    c.client._authorize = AsyncMock(side_effect=exc)
    with pytest.raises(expected):
        await Coordinator.check_account(c)


async def test_setup_rate_limit():
    c = MagicMock()
    c.state = {}
    c.store.async_save = AsyncMock()
    c.client._authorize = AsyncMock(side_effect=RateLimited("600"))
    for _ in range(2):
        with pytest.raises(ConfigEntryNotReady):
            await Coordinator.check_account(c)
    c.client._authorize.assert_awaited_once()
    c.store.async_save.assert_awaited_once()


async def test_settings_before_discovery_and_unchanged(home):
    hass, client = home
    entry = await configure(hass, client)
    c = entry.runtime_data
    options = hass.config_entries.options
    with patch.object(c, "data", {}), patch.dict(c.state, {"catalog": {}}):
        form = await options.async_init(entry.entry_id)
        form = await options.async_configure(
            form["flow_id"], {"next_step_id": "settings"}
        )
        assert "groups" not in form["data_schema"].schema
        await options.async_configure(form["flow_id"], dict(entry.options))
    await hass.async_block_till_done()
    assert entry.runtime_data is c
    assert await hass.config_entries.async_remove(entry.entry_id) is not None
    assert await c.store.async_load() is None


async def test_cold_start_retries_and_restores_without_history_download(home):
    hass, client = home
    entry = await configure(hass, client)
    previous = entry.runtime_data.data
    manager = hass.config_entries
    client._authorize = AsyncMock(side_effect=[TimeoutError(), None])
    client.discover = AsyncMock()
    with (
        patch(f"{BASE}.coordinator.async_get_clientsession"),
        patch(f"{BASE}.coordinator.Client", return_value=client),
    ):
        await manager.async_reload(entry.entry_id)
        assert entry.state == config_entries.ConfigEntryState.SETUP_RETRY
        result = await manager.options.async_init(entry.entry_id)
        assert result["reason"] == "not_loaded"
        await manager.async_reload(entry.entry_id)
        await hass.async_block_till_done()
    assert entry.state == config_entries.ConfigEntryState.LOADED
    assert entry.runtime_data.data == previous
    client.discover.assert_not_awaited()


async def test_cold_start_requests_reauth(home):
    hass, client = home
    entry = await configure(hass, client)
    client._authorize = AsyncMock(side_effect=PasswordExpired())
    with (
        patch(f"{BASE}.coordinator.async_get_clientsession"),
        patch(f"{BASE}.coordinator.Client", return_value=client),
    ):
        await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
    assert entry.state == config_entries.ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert any(f["context"]["source"] == "reauth" for f in flows)
