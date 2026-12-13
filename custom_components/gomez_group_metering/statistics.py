"""External daily statistics. Rebuild cumulative sums from the cached baseline."""

from datetime import datetime, time

from homeassistant.components.recorder.models import (
    StatisticData,
    StatisticMeanType,
    StatisticMetaData,
)
from homeassistant.components.recorder.statistics import async_add_external_statistics
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import VolumeConverter

from .billing import DAY, DOMAIN, ZERO, costs, series


def publish(hass, cache, rates):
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
        if not schedule:
            continue
        usage = {}
        for _, points in items:
            for d, _, delta, _ in points:
                if delta is not None:
                    usage[d] = usage.get(d, ZERO) + delta
        d = min(p[0][0] for _, p in items)
        until = max(p[-1][0] for _, p in items)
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
