from datetime import UTC, datetime

import pytest
from homeassistant import bootstrap, config_entries, loader
from homeassistant.components.recorder.statistics import statistics_during_period
from homeassistant.core import HomeAssistant
from homeassistant.helpers.recorder import async_initialize_recorder, get_instance
from homeassistant.setup import async_setup_component

from custom_components.gomez_group_metering.statistics import publish, verify
from tests.test_statistics import meter, rates


async def test_sqlite(tmp_path):
    hass = HomeAssistant(str(tmp_path))
    hass.config.skip_pip = True
    loader.async_setup(hass)
    hass.config_entries = config_entries.ConfigEntries(hass, {})
    try:
        await bootstrap.async_load_base_functionality(hass)
        async_initialize_recorder(hass)
        assert await async_setup_component(
            hass, "recorder", {"recorder": {"auto_purge": False}}
        )
        db = get_instance(hass)
        await hass.async_start()
        later = {"2025-01-03": ["2", "31"]}
        initial = publish(hass, {"demo": meter}, {"g": later})
        await verify(hass, initial)
        assert initial["gomez_group_metering:cost_g"][-1]["sum"] == 3
        for _ in range(2):
            batches = publish(hass, {"demo": meter}, {"g": rates | later})
            count, first, last = await verify(hass, batches)
            assert (count, str(first), str(last)) == (11, "2025-01-01", "2025-01-03")
        water = "gomez_group_metering:water_demo"
        cost = "gomez_group_metering:cost_g"
        result = await db.async_add_executor_job(
            statistics_during_period,
            hass,
            datetime(2024, 12, 30, tzinfo=UTC),
            datetime(2025, 1, 6, tzinfo=UTC),
            {water, cost},
            "hour",
            None,
            {"sum"},
        )
        assert [p["sum"] for p in result[water]] == [0, 1]
        assert [p["sum"] for p in result[cost]] == [1, 2, 5]
        response = await hass.services.async_call(
            "recorder",
            "get_statistics",
            {
                "start_time": "2024-12-30 00:00:00",
                "end_time": "2025-01-06 00:00:00",
                "statistic_ids": [water, cost],
                "period": "day",
                "types": ["state", "sum", "change"],
            },
            blocking=True,
            return_response=True,
        )
        assert response["statistics"][water][-1]["state"] == 4
        batches[water][-1]["sum"] += 1
        with pytest.raises(ValueError, match="10/11"):
            await verify(hass, batches)
        # Only the affected supply loses costs before the new first date.
        other = dict(meter, group="other")
        cache = {"demo": meter, "second": other}
        schedules = {"g": rates | later, "other": rates}
        await verify(hass, publish(hass, cache, schedules))
        for updated, expected in [
            ({"g": later, "other": rates}, [3]),
            ({"other": rates}, []),
        ]:
            await verify(hass, publish(hass, cache, updated, previous_rates=schedules))
            for prefix in ("fixed", "variable", "cost"):
                target = f"gomez_group_metering:{prefix}_g"
                untouched = f"gomez_group_metering:{prefix}_other"
                data = await db.async_add_executor_job(
                    statistics_during_period,
                    hass,
                    datetime(2024, 12, 30, tzinfo=UTC),
                    datetime(2025, 1, 6, tzinfo=UTC),
                    {water, target, untouched},
                    "hour",
                    None,
                    {"sum"},
                )
                assert len(data.get(target, [])) == len(expected)
                if prefix == "cost":
                    assert [row["sum"] for row in data.get(target, [])] == expected
                assert len(data[untouched]) == 3
                assert [row["sum"] for row in data[water]] == [0, 1]
            schedules = updated
    finally:
        await hass.async_stop(force=True)
