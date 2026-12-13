"""Pure calculations. Monetary rounding only at presentation."""

from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal as D
from hashlib import sha256

DOMAIN = "gomez_group_metering"
DAY = timedelta(days=1)
ZERO = D(0)


def key(*parts):
    return sha256(repr(parts).encode()).hexdigest()[:24]


def blocks(start, end):
    while start <= end:
        finish = min(end, start + 199 * DAY)
        yield start, finish
        start = finish + DAY


def tariff(rates, d):
    effective = max((k for k in rates if k <= d.isoformat()), default=None)
    if not effective:
        return None
    price, fixed = rates[effective]
    return D(price), D(fixed)


def costs(rates, d, usage):
    rate = tariff(rates, d)
    if not rate:
        return None
    price, fixed = rate
    return usage * price, fixed / monthrange(d.year, d.month)[1]


def series(rows):
    """Cumulative measured volume, preserving gaps and true zeroes."""
    total = ZERO
    previous = None
    for ds, (value, amount, kind) in sorted(rows.items()):
        if value is None:
            continue
        v = D(value)
        delta = D(amount) if amount is not None else None
        if previous is not None:
            if v < previous:
                # A replacement needs independent evidence before counting the offset.
                delta = None
            else:
                delta = v - previous
        if delta is not None and delta >= 0:
            total += delta
        yield date.fromisoformat(ds), v, delta, total
        previous = v


def invoice(meters, rates, today):
    """Only estimate when all meters share a measured baseline and end date."""
    result = {}
    rate = tariff(rates, today)
    if rate:
        result.update(price=rate[0], fixed=rate[1])
    starts = {m["billing_date"] for m in meters}
    ends = {m["planned"] for m in meters}
    if len(starts) != 1 or None in starts:
        return result
    start = date.fromisoformat(starts.pop())
    end = (
        date.fromisoformat(ends.pop()) if len(ends) == 1 and None not in ends else None
    )
    result.update(start=start, planned=end)
    if end:
        result["remaining"] = max(0, (end - today).days)
    if today < start or (end and end <= start):
        return result
    until = min(today, end or today)
    priced = True
    fixed = ZERO
    for i in range(1, (until - start).days + 1):
        charge = costs(rates, start + i * DAY, ZERO)
        if charge is None:
            priced = False
            break
        fixed += charge[1]
    if priced:
        result["accrued"] = fixed
    volume = variable = ZERO
    last = set()
    for meter in meters:
        base = meter["rows"].get(start.isoformat())
        if not base or base[0] is None:
            return result
        previous = D(base[0])
        latest = start
        for d, v, _, _ in series(meter["rows"]):
            if start < d <= until:
                if v < previous:
                    return result
                volume += v - previous
                if priced:
                    variable += costs(rates, d, v - previous)[0]
                previous = v
                latest = d
        last.add(latest)
    if len(last) != 1 or start in last:
        return result
    elapsed = (last.pop() - start).days
    result["period"] = volume
    if not priced:
        return result
    result.update(variable=variable, bill=variable + fixed)
    if end and rate and today <= end:
        duration = (end - start).days
        months = (end.year - start.year) * 12 + end.month - start.month
        if (
            months > 0
            and len({tariff(rates, start + i * DAY) for i in range(1, duration + 1)})
            == 1
        ):
            result["forecast"] = (
                volume * duration / elapsed * rate[0] + months * rate[1]
            )
    return result
