from datetime import date, datetime
from decimal import Decimal as D
from unittest.mock import patch
from zoneinfo import ZoneInfo

from custom_components.gomez_group_metering.billing import (
    DAY,
    blocks,
    invoice,
    series,
    tariff,
)
from custom_components.gomez_group_metering.coordinator import retry_seconds, schedule
from custom_components.gomez_group_metering.statistics import publish

rates = {"2025-01-01": ["2", "31"]}
rows = {
    "2025-01-01": ["3", "0", "REAL"],
    "2025-01-02": [None, None, None],
    "2025-01-03": ["4", "1", "REAL"],
}
meter = {
    "water": True,
    "group": "g",
    "name": "Demo",
    "rows": rows,
    "billing_date": "2025-01-01",
    "planned": "2025-03-01",
}


def test_blocks():
    start = date(2023, 1, 1)
    pairs = list(blocks(start, start + 400 * DAY))
    assert [(b - a).days + 1 for a, b in pairs] == [200, 200, 1]
    assert pairs[1][0] == pairs[0][1] + DAY


def test_gaps_and_reset():
    points = list(series({**rows, "2025-01-04": ["1", "0", "REAL"]}))
    assert len(points) == 3 and points[-1][-1] == 1 and points[-1][-2] is None


def test_invoice():
    v = invoice([meter, meter], rates, date(2025, 1, 3))
    assert v["variable"] == 4 and v["accrued"] == 2 and v["bill"] == 6
    assert v["forecast"] == 180
    assert "bill" not in invoice([meter], {}, date(2025, 1, 3))


def test_rates():
    r = {**rates, "2025-02-01": ["3.05", "32"]}
    assert tariff(r, date(2025, 1, 31)) == (2, 31)
    assert tariff(r, date(2025, 2, 1))[0] == D("3.05")


def test_schedule():
    now = datetime(2026, 3, 28, 21, tzinfo=ZoneInfo("Europe/Madrid"))
    target = schedule(now, {})
    assert target.hour == 5 and target.minute == 30 and target.day == 29
    assert retry_seconds("600") == 600 and retry_seconds(None) == 3600


def test_recorder_validation():
    with patch("homeassistant.components.recorder.statistics.get_instance") as recorder:
        for _ in range(2):
            publish(None, {"a": meter, "b": meter}, {"g": rates})
        calls = recorder.return_value.async_import_statistics.call_args_list
        assert len(calls) == 10 and calls[:5] == calls[5:]
        meta, points, _ = calls[4].args
        assert meta["statistic_id"].endswith(":cost_g")
        assert points[-1]["sum"] == 7
        assert all(p["start"].tzinfo for p in points)


def test_correction():
    changed = {**rows, "2025-01-02": ["3.5", "0.5", "REAL"]}
    assert list(series(changed))[-1][-1] == 1


def test_no_tariff_keeps_volume():
    bill = invoice([meter], {}, date(2025, 1, 3))
    assert bill["period"] == 1 and "bill" not in bill


def test_missing_baseline():
    bill = invoice([{**meter, "billing_date": "2025-01-02"}], rates, date(2025, 1, 3))
    assert "period" not in bill and "forecast" not in bill


def test_invoice_incomplete_or_changed_period():
    today = date(2025, 1, 3)
    for altered in (
        dict(billing_date=None),
        dict(planned="2024-12-01"),
        dict(rows={**rows, "2025-01-03": ["1", "0", "REAL"]}),
    ):
        assert "bill" not in invoice([{**meter, **altered}], rates, today)
    assert "forecast" not in invoice([dict(meter, planned=None)], rates, today)
    assert "forecast" not in invoice(
        [meter], {**rates, "2025-02-01": ["3", "31"]}, today
    )


def test_statistics_partial_data():
    cache = {
        "other": dict(meter, water=False),
        "empty": dict(meter, rows={}),
        "real": dict(meter, rows={**rows, "2025-01-01": ["3", None, "REAL"]}),
    }
    with patch("homeassistant.components.recorder.statistics.get_instance"):
        batches = publish(
            None,
            cache,
            {"g": {"2025-02-01": ["2", "4"]}},
            previous_rates={"other": rates},
        )
        assert list(batches) == ["gomez_group_metering:water_real"]
