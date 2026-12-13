"""Only the fields needed for metering."""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import NotRequired, TypedDict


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


type Rows = dict[str, list[str | None]]
type Tariff = dict[str, list[str]]
type Rates = dict[str, Tariff]
type Value = Decimal | date | int | str | None
type Values = dict[str, Value]
type Point = tuple[date, Decimal, Decimal | None, Decimal]


class Snapshot(TypedDict):
    """JSON-compatible meter record, including legacy cache entries."""

    group: str
    serial: NotRequired[str | None]
    name: str
    water: bool
    unit: str
    hours: list[str | list[list[str | None]]]
    hourly: bool
    billing_date: str | None
    billing_value: str | None
    planned: str | None
    rows: Rows


type Inventory = dict[str, Snapshot]


class Cache(TypedDict, total=False):
    meters: Inventory
    inactive: Inventory
    catalog: dict[str, str]
    groups: list[str]
    rates: Rates
    limited_until: float
    next_allowed: float
    last: float
    published: bool
    sync_failed: bool
