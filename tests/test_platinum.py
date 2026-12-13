"""Check the real sensor registry, shared session and monetary boundaries."""

from dataclasses import replace
from datetime import date
from decimal import Decimal as D
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import entity_registry as er

from custom_components.gomez_group_metering.billing import DAY, invoice
from custom_components.gomez_group_metering.coordinator import Coordinator, handoff
from custom_components.gomez_group_metering.models import Reading, Series
from tests.test_config_flow import BASE, configure
from tests.test_config_flow import home as home
from tests.test_silver import entity


async def test_water_display_precision(home):
    hass, client = home
    meter = (await client.discover())[0]
    client.discover = AsyncMock(
        return_value=[
            replace(meter, hourly=True),
            replace(meter, supply=3, name="Heating", unit="kWh"),
        ]
    )
    client.hourly = AsyncMock(return_value=[("12", D("4.001"), D("0.001"))])

    async def daily(m, start, end):
        return Series(
            m.unit,
            False,
            (
                Reading(end - DAY, D("4"), None, "REAL"),
                Reading(end, D("4.001"), D("0.001"), "REAL"),
            ),
        )

    client.daily = daily
    entry = await configure(hass, client)
    c = entry.runtime_data
    registry = er.async_get(hass)
    k, heat = c.data
    for status in ("last_sync", "next_sync"):
        assert (
            hass.states.get(entity(hass, "sensor", entry.unique_id, status)).attributes[
                "device_class"
            ]
            == "timestamp"
        )
    group = c.data[k]["group"]

    def options(key, label):
        return registry.async_get(entity(hass, "sensor", key, label)).options.get(
            "sensor", {}
        )

    for label in ("reading", "hourly_usage", "daily", "month", "year", "billing_value"):
        assert options(k, label)["suggested_display_precision"] == 3
    assert options(group, "period")["suggested_display_precision"] == 3
    assert options(heat, "reading").get("suggested_display_precision") != 3
    assert options(group, "bill").get("suggested_display_precision") != 3
    assert hass.states.get(entity(hass, "sensor", k, "daily")).state == "0.001"
    reading = entity(hass, "sensor", k, "reading")
    assert hass.states.get(reading).state == "4.001"
    registry.async_update_entity_options(
        reading, "sensor", {"display_precision": 1, "suggested_display_precision": 2}
    )
    handoff(hass, entry.unique_id, client)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert options(k, "reading")["display_precision"] == 1
    assert options(k, "reading")["suggested_display_precision"] == 3
    assert hass.states.get(reading).state == "4.001"


async def test_shared_session(home):
    hass, client = home
    entry = await configure(hass, client)
    with patch(f"{BASE}.coordinator.async_get_clientsession") as session:
        coordinator = Coordinator(hass, entry)
        session.assert_called_once_with(hass)
        assert coordinator.client._session is session.return_value


async def test_missing_entry_identity(home):
    hass, _ = home
    with pytest.raises(ConfigEntryAuthFailed):
        Coordinator(hass, MagicMock(unique_id=None))


def test_multiple_tariffs_no_rounding():
    meter = {
        "billing_date": "2025-01-01",
        "planned": None,
        "rows": {
            "2025-01-01": ["1", None, None],
            "2025-01-02": ["1.001", "0.001", None],
            "2025-01-03": ["1.004", "0.003", None],
        },
    }
    bill = invoice(
        [meter, meter],
        {"2025-01-01": ["1.2345", "31"], "2025-01-03": ["2.3456", "31"]},
        date(2025, 1, 3),
    )
    assert bill["period"] == D("0.008")
    assert bill["variable"] == D("0.0165426")
    assert bill["bill"] == D("2.0165426")
