"""External daily statistics. Rebuild cumulative sums from the cached baseline."""

import asyncio
from datetime import date, datetime, time, timedelta
from math import isclose

from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.models import (
    StatisticData,
    StatisticMeanType,
    StatisticMetaData,
)
from homeassistant.components.recorder.statistics import (
    async_add_external_statistics,
    statistics_during_period,
)
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import VolumeConverter

from .billing import DAY, DOMAIN, ZERO, costs, series


def remove_unpriced_costs(hass, group, old, new, last):
    """Clear only previously priced dates before the new first rate."""
    if not old:
        return
    start = date.fromisoformat(min(old))
    end = last + DAY
    if new:
        end = min(end, date.fromisoformat(min(new)))
    if start >= end:
        return

    def midnight(day):
        return dt_util.as_utc(
            datetime.combine(day, time.min, dt_util.DEFAULT_TIME_ZONE)
        )

    get_instance(hass).async_clear_statistics(
        [f"{DOMAIN}:{label}_{group}" for label in ("variable", "fixed", "cost")],
        start_time=midnight(start),
        end_time=midnight(end),
    )


def publish(hass, cache, rates, previous_rates=None):
    batches = {}

    def send(k, name, unit, values):
        if not values:
            return
        meta = StatisticMetaData(
            source=DOMAIN,
            statistic_id=f"{DOMAIN}:{k}",
            name=name,
            mean_type=StatisticMeanType.NONE,
            has_sum=True,
            unit_of_measurement=unit,
            unit_class=VolumeConverter.UNIT_CLASS if unit == "m³" else None,
        )
        points = [
            StatisticData(
                start=dt_util.as_utc(
                    datetime.combine(d, time(0), dt_util.DEFAULT_TIME_ZONE)
                ),
                state=float(v),
                sum=float(total),
            )
            for d, v, total in values
        ]
        async_add_external_statistics(hass, meta, points)
        batches[meta["statistic_id"]] = points

    groups = {}
    for k, m in cache.items():
        if not m["water"]:
            continue
        points = list(series(m["rows"]))
        send(
            "water_" + k, m["name"], "m³", [(d, v, total) for d, v, _, total in points]
        )
        if points:
            groups.setdefault(m["group"], []).append((m, points))
    for group, items in groups.items():
        schedule = rates.get(group, {})
        until = max(p[-1][0] for _, p in items)
        if previous_rates:
            remove_unpriced_costs(
                hass, group, previous_rates.get(group), schedule, until
            )
        if not schedule:
            continue
        usage = {}
        for _, points in items:
            for d, _, delta, _ in points:
                if delta is not None:
                    usage[d] = usage.get(d, ZERO) + delta
        d = min(p[0][0] for _, p in items)
        fixed = variable = ZERO
        curves = {k: [] for k in ("variable", "fixed", "cost")}
        while d <= until:
            pair = costs(schedule, d, usage.get(d, ZERO))
            if pair:
                variable += pair[0]
                fixed += pair[1]
                for label, total in zip(curves, (variable, fixed, variable + fixed)):
                    curves[label].append((d, total, total))
            d += DAY
        for label, curve in curves.items():
            send(label + "_" + group, items[0][0]["name"] + " " + label, "EUR", curve)
    return batches


async def verify(hass, batches):
    """Read back the requested rows after Recorder has processed queued jobs."""
    db = get_instance(hass)
    async with asyncio.timeout(60):
        await db.async_block_till_done()
        start = min(points[0]["start"] for points in batches.values())
        end = max(points[-1]["start"] for points in batches.values())
        result = await db.async_add_executor_job(
            statistics_during_period,
            hass,
            start,
            end + timedelta(hours=1),
            set(batches),
            "hour",
            None,
            {"state", "sum"},
        )
    verified = 0
    for identifier, points in batches.items():
        stored = {row["start"]: row for row in result.get(identifier, [])}
        for point in points:
            row = stored.get(point["start"].timestamp(), {})
            if all(
                row.get(field) is not None
                and isclose(row[field], point[field], abs_tol=1e-8, rel_tol=1e-12)
                for field in ("state", "sum")
            ):
                verified += 1
    expected = sum(map(len, batches.values()))
    if verified != expected:
        raise ValueError(f"Recorder verified {verified}/{expected} rows")
    return verified, dt_util.as_local(start).date(), dt_util.as_local(end).date()
