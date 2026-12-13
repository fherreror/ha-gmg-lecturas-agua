from datetime import UTC, datetime

from homeassistant import bootstrap, config_entries, loader
from homeassistant.components.recorder.statistics import statistics_during_period
from homeassistant.core import HomeAssistant
from homeassistant.helpers.recorder import async_initialize_recorder, get_instance
from homeassistant.setup import async_setup_component

from custom_components.gomez_group_metering.statistics import publish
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
        for _ in range(2):
            publish(hass, {"demo": meter}, {"g": rates})
            await db.async_block_till_done()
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
    finally:
        await hass.async_stop(force=True)
