"""Daily slots and late readings using a synthetic account."""

from datetime import datetime
from decimal import Decimal
from unittest.mock import patch

from homeassistant.helpers.event import async_track_time_change
from homeassistant.util import dt as dt_util

from custom_components.gomez_group_metering.billing import DAY
from custom_components.gomez_group_metering.coordinator import (
    missing_yesterday,
    retry_hours,
)
from custom_components.gomez_group_metering.models import Reading, Series
from tests.test_config_flow import BASE, configure
from tests.test_config_flow import home as home
from tests.test_silver import press


def test_slots_and_partial_data():
    noon = datetime(2026, 12, 14, 12)
    assert retry_hours(noon, {}) == []
    assert retry_hours(noon, {"retry_count": 1, "retry_hours": 8}) == [20]
    assert retry_hours(noon, {"retry_count": 2, "retry_hours": 6}) == [18]
    meters = {
        "a": {"rows": {"2026-12-13": ["0"]}},
        "b": {"rows": {"2026-12-13": [None]}},
    }
    assert missing_yesterday(meters, noon.date())
    meters["b"]["rows"]["2026-12-13"] = ["1"]
    assert not missing_yesterday(meters, noon.date())


async def test_conditional_retries(home):
    hass, client = home
    entry = await configure(hass, client)
    assert entry.options["retry_count"] == 0
    flow = hass.config_entries.options
    form = await flow.async_init(entry.entry_id)
    form = await flow.async_configure(form["flow_id"], {"next_step_id": "settings"})
    with patch(
        f"{BASE}.coordinator.async_track_time_change", wraps=async_track_time_change
    ) as track:
        await flow.async_configure(
            form["flow_id"], {"clock": "05:15:00", "retry_count": 2, "retry_hours": 6}
        )
        await hass.async_block_till_done()
    c = entry.runtime_data
    track.assert_any_call(hass, c.retry_missing, hour=[11, 17], minute=15, second=0)
    first = dt_util.now().replace(hour=5, minute=15, second=0, microsecond=0, fold=0)
    second = first.replace(hour=11)
    third = first.replace(hour=17)
    assert c.next_sync(first - DAY / 24) == first
    assert c.next_sync(first) == second
    assert c.next_sync(second) == third
    assert c.next_sync(third) == first + DAY
    with patch.object(client, "daily", wraps=client.daily) as daily:
        c.state["next_allowed"] = 0
        await c.retry_missing(second)
        daily.assert_awaited_once()
        daily.return_value = Series(
            "m³", False, (Reading(first.date() - DAY, Decimal("1"), None, None),)
        )
        c.state["next_allowed"] = 0
        await press(hass, entry)
        assert c.next_sync(second) == first + DAY
        c.state["next_allowed"] = 0
        await c.retry_missing(third)
        assert daily.await_count == 2
