"""Simulate provider failures and exercise Home Assistant's actual button services."""

import asyncio
import logging
from dataclasses import replace
from datetime import date
from decimal import Decimal
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er

from custom_components.gomez_group_metering.api import RateLimited, TemporaryError
from custom_components.gomez_group_metering.billing import DAY, DOMAIN
from custom_components.gomez_group_metering.models import Reading, Series
from tests.test_config_flow import BASE, configure
from tests.test_config_flow import home as home


def entity(hass, platform, k, label):
    result = er.async_get(hass).async_get_entity_id(platform, DOMAIN, f"{k}_{label}")
    assert result
    return result


async def press(hass, entry, label="update"):
    target = entity(hass, "button", entry.unique_id, label)
    await hass.services.async_call(
        "button", "press", {"entity_id": target}, blocking=True
    )


async def test_outage_and_recovery(home, caplog):
    hass, client = home
    entry = await configure(hass, client)
    c = entry.runtime_data
    meter = next(iter(c.data))
    reading = entity(hass, "sensor", meter, "reading")
    daily = entity(hass, "sensor", meter, "daily")
    flag = entity(hass, "binary_sensor", entry.unique_id, "success")
    before = hass.states.get(reading).state
    assert Decimal(before) == 2
    assert hass.states.get(daily).state == "unknown"
    with pytest.raises(ServiceValidationError):
        await press(hass, entry, "history")
    caplog.set_level(logging.INFO, logger=f"{BASE}.coordinator")
    with patch.object(client, "discover", side_effect=TemporaryError("private-detail")):
        for _ in range(2):
            c.state["next_allowed"] = 0
            with pytest.raises(HomeAssistantError) as exc:
                await press(hass, entry)
            assert exc.value.translation_key == "sync_failed"
            assert hass.states.get(reading).state == "unavailable"
            assert hass.states.get(flag).state == "off"
            assert (await c.store.async_load())["sync_failed"]
    assert caplog.text.count(f"{DOMAIN} is unavailable") == 1
    assert "private-detail" not in caplog.text
    for _ in range(2):
        c.state["next_allowed"] = 0
        await c.scheduled(None)
    assert caplog.text.count(f"Fetching {DOMAIN} data recovered") == 1
    assert hass.states.get(reading).state == before
    assert hass.states.get(flag).state == "on"
    assert not c.state["sync_failed"]


async def test_limits_and_auth(home):
    hass, client = home
    entry = await configure(hass, client)
    c = entry.runtime_data
    with patch.object(client, "discover", side_effect=RateLimited("900")) as discover:
        c.state["next_allowed"] = 0
        await c.scheduled(None)
        assert c.state["limited_until"] == c.state["next_allowed"]
        await c.scheduled(None)
        discover.assert_awaited_once()
    c.state["next_allowed"] = 0
    with patch.object(client, "discover", return_value=[]):
        await c.scheduled(None)
        assert not c.last_update_success
    client.account = 77
    c.state["next_allowed"] = 0
    await c.scheduled(None)
    await hass.async_block_till_done()
    assert any(
        f["context"]["source"] == "reauth"
        for f in hass.config_entries.flow.async_progress()
    )


async def test_unload_during_import(home):
    hass, client = home
    entry = await configure(hass, client)
    c = entry.runtime_data
    c.state["next_allowed"] = 0
    started = asyncio.Event()

    async def wait():
        started.set()
        await asyncio.Event().wait()

    client.discover = wait
    task = asyncio.create_task(c.run_sync(full=True, manual=True))
    await asyncio.wait_for(started.wait(), 5)
    assert await hass.config_entries.async_unload(entry.entry_id)
    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(task, 3)
    assert not c.lock.locked() and not c.full and not c._listeners


async def test_hourly_and_selection(home):
    hass, client = home
    entry = await configure(hass, client)
    c = entry.runtime_data
    today = date.today()
    water = (await client.discover())[0]
    heat = replace(
        water,
        supply=3,
        name="Calefacción",
        unit="kWh",
        hourly=True,
        billing_date=today - 20 * DAY,
        planned=today + DAY,
    )
    client.discover = AsyncMock(
        return_value=[
            replace(water, name="Agua caliente"),
            heat,
            replace(heat, supply=4, unit="units", hourly=False),
        ]
    )
    client.hourly = AsyncMock(
        return_value=[("10", Decimal(1), None), ("11", Decimal(2), Decimal(1))]
    )
    client.daily = AsyncMock(
        return_value=Series(
            "kWh",
            False,
            (
                Reading(today - 2 * DAY, Decimal(1), None, "REAL"),
                Reading(today - DAY, Decimal(2), Decimal(1), "REAL"),
                Reading(today, None, None, None),
            ),
        )
    )
    for _ in range(2):
        c.state["next_allowed"] = 0
        await c.scheduled(None)
        await hass.async_block_till_done()
    client.hourly.assert_awaited_once_with(heat, today - DAY)
    k = next(k for k, v in c.data.items() if v["hourly"])
    assert c.values[k]["hourly_usage"] == "1"
    assert c.values[k]["daily"] == 1
    assert (
        hass.states.get(entity(hass, "sensor", k, "reading")).attributes["device_class"]
        == "energy"
    )
    hass.config_entries.async_update_entry(
        entry,
        options={
            **entry.options,
            "automatic": False,
            "groups": [c.data[k]["group"]],
            "since": str(today - 200 * DAY),
        },
    )
    c.state["next_allowed"] = 0
    await c.midnight(None)
    await c.scheduled(None)
    assert c.values[entry.unique_id]["next_sync"] is None
    assert len(c.data) == 3
    await c.run_sync(full=True, manual=True)
    assert list(c.data) == [k] and len(c.state["inactive"]) == 2


async def test_storage_errors(home):
    hass, client = home
    entry = await configure(hass, client)
    c = entry.runtime_data
    c.state["next_allowed"] = 0
    with (
        patch.object(c.store, "async_save", side_effect=OSError("private-detail")),
        pytest.raises(HomeAssistantError) as exc,
    ):
        await press(hass, entry)
    assert exc.value.translation_key == "sync_failed"


async def test_history_status_and_cached_repricing(home):
    from custom_components.gomez_group_metering.coordinator import Coordinator, handoff

    hass, client = home
    entry = await configure(hass, client)
    c = entry.runtime_data
    group = next(iter(c.data.values()))["group"]
    rates = {group: {"2024-01-01": ["2", "4"]}}
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "statistics": True, "rates": rates}
    )
    with pytest.raises(HomeAssistantError) as exc:
        await c.check_history()
    assert exc.value.translation_key == "recorder"
    hass.config.components.add("logbook")
    hass.config.components.add("recorder")
    with (
        patch("homeassistant.components.logbook.async_log_entry") as log,
        patch(
            f"{BASE}.statistics.publish", return_value={"water_demo": [{}]}
        ) as publish,
        patch(
            f"{BASE}.statistics.verify", return_value=(1, date.today(), date.today())
        ) as verify,
    ):
        await c.check_history()
        assert "No valid water" in log.call_args.args[2]
        c.state["next_allowed"] = 0
        await press(hass, entry, "history")
        assert "Verified 1 rows" in log.call_args.args[2]
        assert c.state["rates"] == rates
        verify.side_effect = ValueError("private-detail")
        c.state["next_allowed"] = 0
        with pytest.raises(HomeAssistantError) as exc:
            await press(hass, entry, "history")
        assert exc.value.translation_key == "verify"
        assert "History import failed" in log.call_args.args[2]
        assert "private-detail" not in str(log.call_args)
        hass.config_entries.async_update_entry(
            entry, options={**entry.options, "rates": {}}
        )
        handoff(hass, entry.unique_id, client)
        restored = Coordinator(hass, entry)
        await restored.start()
        assert publish.call_args.kwargs["previous_rates"] == rates
        assert restored.state["rates"] == {}
        restored.state["meters"]["empty"] = dict(next(iter(c.data.values())), rows={})
        restored.publish()


async def test_empty_and_cancel(home):
    hass, client = home
    entry = await configure(hass, client)
    c = entry.runtime_data
    m = (await client.discover())[0]
    client.discover = AsyncMock(
        return_value=[replace(m, billing_date=None, identifier=9)]
    )
    client.daily = AsyncMock(return_value=Series("m³", False, ()))
    c.state["next_allowed"] = 0
    await c.scheduled(None)
    assert "reading" not in c.values[next(iter(c.data))]
    c.state["next_allowed"] = 0
    with (
        patch.object(c, "async_refresh", side_effect=asyncio.CancelledError),
        pytest.raises(asyncio.CancelledError),
    ):
        await c.sync()
    assert not c.lock.locked()


def test_expiring_handoff_and_labels():
    from unittest.mock import MagicMock

    from custom_components.gomez_group_metering.coordinator import handoff
    from custom_components.gomez_group_metering.naming import labels

    hass = MagicMock()
    hass.data = {}
    handoff(hass, "one", object())
    expire = hass.loop.call_later.call_args.args[1]
    handoff(hass, "one", object())
    expire()
    assert "one" in hass.data[f"{DOMAIN}_pending"]
    hass.loop.call_later.call_args.args[1]()
    assert not hass.data[f"{DOMAIN}_pending"]
    assert (
        labels({"a": "Agua caliente"}, "meter", "es")["a"] == "Agua caliente · Contador"
    )


async def test_failed_sync_survives_reload(home):
    from custom_components.gomez_group_metering.coordinator import handoff

    hass, client = home
    entry = await configure(hass, client)
    c = entry.runtime_data
    reading = entity(hass, "sensor", next(iter(c.data)), "reading")
    c.state["next_allowed"] = 0
    with patch.object(client, "discover", side_effect=TimeoutError()) as discover:
        await c.scheduled(None)
        handoff(hass, entry.unique_id, client)
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
        discover.assert_awaited_once()
        assert hass.states.get(reading).state == "unavailable"
    entry.runtime_data.state["next_allowed"] = 0
    await press(hass, entry)
    assert Decimal(hass.states.get(reading).state) == 2
