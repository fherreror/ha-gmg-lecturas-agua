"""Only the fields needed for metering."""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal


@dataclass(frozen=True, repr=False)
class Tokens:
    access: str
    refresh: str
    expires: float


@dataclass(frozen=True)
class Meter:
    tenant: str = field(repr=False)
    supply: int
    identifier: int = field(repr=False)
    name: str
    unit: str | None
    hourly: bool
    billing_date: date | None
    billing_value: Decimal | None
    planned: date | None
    serial: str | None = field(default=None, repr=False)


@dataclass(frozen=True)
class Reading:
    day: date
    value: Decimal | None
    consumption: Decimal | None
    kind: str | None


@dataclass(frozen=True)
class Series:
    unit: str
    estimated: bool
    readings: tuple[Reading, ...]
