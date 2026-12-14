"""One shared synchronization per account."""

import asyncio
import logging
from collections.abc import Mapping
from datetime import date, datetime, time
from email.utils import parsedate_to_datetime
from typing import TYPE_CHECKING, Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import (
    ConfigEntryAuthFailed,
    ConfigEntryNotReady,
    HomeAssistantError,
    ServiceValidationError,
)
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
    UpdateFailedUnreachable,
)
from homeassistant.util import dt as dt_util

from .api import ApiError, AuthError, Client, RateLimited, TemporaryError
from .billing import DAY, DOMAIN, blocks, invoice, key, series
from .models import Cache, Inventory, Meter, Rows, Snapshot, Values

if TYPE_CHECKING:
    from .statistics import Batches

_LOGGER = logging.getLogger(__name__)


def identity(account: str, m: Meter) -> tuple[str, str]:
    group = key(account, m.tenant, m.supply)
    return group, key(group, m.identifier)


def schedule(now: datetime, options: Mapping[str, Any]) -> datetime:
    clock = time.fromisoformat(options.get("clock", "05:30"))
    target = datetime.combine(now.date(), clock, now.tzinfo)
    return target if target > now else target + DAY


def retry_hours(primary: datetime, options: Mapping[str, Any]) -> list[int]:
    """Anchor local slots to the primary clock, including after a reload."""
    step = options.get("retry_hours", 6)
    return list(range(primary.hour + step, 24, step))[: options.get("retry_count", 0)]


def missing_yesterday(meters: Inventory, today: date) -> bool:
    """Check selected active meters only. A zero reading is valid."""
    day = (today - DAY).isoformat()
    return any(m["rows"].get(day, [None])[0] is None for m in meters.values())


def retry_seconds(value: str | None) -> int:
    try:
        if str(value).isdigit():
            return max(300, int(str(value)))
        return max(
            300,
            int((parsedate_to_datetime(str(value)) - dt_util.utcnow()).total_seconds())
            + 1,
        )
    except ValueError, TypeError, OverflowError, AttributeError:
        return 3600


type GMGConfigEntry = ConfigEntry[Coordinator]


def handoff(hass: HomeAssistant, account: str | None, client: Client) -> None:
    """Pass a validated client once across a flow/reload, never persist it."""
    pending = hass.data.setdefault(f"{DOMAIN}_pending", {})
    pending[account] = client

    def expire() -> None:
        if pending.get(account) is client:
            pending.pop(account)

    hass.loop.call_later(30, expire)


class Coordinator(DataUpdateCoordinator[Inventory]):
    def __init__(self, hass: HomeAssistant, entry: GMGConfigEntry) -> None:
        super().__init__(
            hass, logging.getLogger(__name__), name=DOMAIN, config_entry=entry
        )
        self.entry = entry
        if not entry.unique_id:
            raise ConfigEntryAuthFailed(
                translation_domain=DOMAIN, translation_key="account"
            )
        self.account = entry.unique_id
        self.batches: Batches = {}
        self.client: Client = hass.data.get(f"{DOMAIN}_pending", {}).pop(
            entry.unique_id, None
        ) or Client(
            async_get_clientsession(hass),
            entry.data["username"],
            entry.data["password"],
        )
        self.store: Store[Cache] = Store(
            hass, 1, f"{DOMAIN}.{entry.entry_id}", private=True
        )
        self.state: Cache = {}
        self.lock = asyncio.Lock()
        self.full = False
        self.values: dict[str, Values] = {}
        self.present: set[str] = set()
        self.devices: dict[str, str] = {}

    async def check_account(self) -> None:
        """Check authentication before scheduling work, reusing valid tokens."""
        now = dt_util.now().timestamp()
        if self.state.get("limited_until", 0) > now:
            raise ConfigEntryNotReady(
                translation_domain=DOMAIN, translation_key="limited"
            )
        try:
            async with asyncio.timeout(8):
                await self.client._authorize()
        except AuthError as err:
            raise ConfigEntryAuthFailed(
                translation_domain=DOMAIN, translation_key="auth"
            ) from err
        except RateLimited as err:
            self.state["limited_until"] = dt_util.now().timestamp() + retry_seconds(
                err.retry_after
            )
            await self.store.async_save(self.state)
            raise ConfigEntryNotReady(
                translation_domain=DOMAIN, translation_key="limited"
            ) from err
        except (ApiError, TimeoutError) as err:
            raise ConfigEntryNotReady(
                translation_domain=DOMAIN, translation_key="offline"
            ) from err
        if self.client.account is None:
            raise ConfigEntryNotReady(
                translation_domain=DOMAIN, translation_key="invalid"
            )
        if key(self.client.account) != self.account:
            raise ConfigEntryAuthFailed(
                translation_domain=DOMAIN, translation_key="account"
            )

    async def start(self) -> None:
        self.state = await self.store.async_load() or {}
        await self.check_account()
        self.async_set_updated_data(self.state.get("meters", {}))
        self.last_update_success = not self.state.get("sync_failed", False)
        self.derive()
        now = dt_util.now()
        target = schedule(now, self.entry.options)
        self.entry.async_on_unload(
            async_track_time_change(
                self.hass,
                self.scheduled,
                hour=target.hour,
                minute=target.minute,
                second=target.second,
            )
        )
        if self.entry.options.get("automatic", True) and (
            hours := retry_hours(target, self.entry.options)
        ):
            self.entry.async_on_unload(
                async_track_time_change(
                    self.hass,
                    self.retry_missing,
                    hour=hours,
                    minute=target.minute,
                    second=target.second,
                )
            )
        self.entry.async_on_unload(
            async_track_time_change(
                self.hass, self.midnight, hour=0, minute=0, second=1
            )
        )
        self.entry.async_on_unload(async_at_started(self.hass, self.check_recorder))
        last = self.state.get("last", 0)
        if (
            not last
            or self.state.get("groups", []) != self.entry.options.get("groups", [])
            or (
                self.entry.options.get("automatic", True)
                and last < (target - DAY).timestamp()
            )
        ):
            self.entry.async_create_background_task(
                self.hass, self.sync(), "GGM initial sync"
            )
        elif self.entry.options.get("statistics") and (
            not self.state.get("published")
            or self.state.get("rates") != self.entry.options.get("rates", {})
        ):
            self.publish()
            await self.store.async_save(self.state)

    @callback
    def check_recorder(self, hass: HomeAssistant) -> None:
        """Check only after startup, when Recorder has had time to load."""
        issue = f"recorder_{self.entry.entry_id}"
        if (
            self.entry.options.get("statistics")
            and "recorder" not in hass.config.components
        ):
            ir.async_create_issue(
                hass,
                DOMAIN,
                issue,
                config_entry_id=self.entry.entry_id,
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key="missing_recorder",
            )
        else:
            ir.async_delete_issue(hass, DOMAIN, issue)

    async def midnight(self, now: datetime) -> None:
        self.derive()
        self.async_update_listeners()

    async def scheduled(self, now: datetime) -> None:
        if self.entry.options.get("automatic", True):
            await self.run_slot()

    async def retry_missing(self, now: datetime) -> None:
        """Recheck the cache so manual updates can satisfy pending retries."""
        if not now.fold and missing_yesterday(self.state.get("meters", {}), now.date()):
            await self.run_slot()

    async def run_slot(self) -> None:
        """Advance the diagnostic even when a cooldown or outage prevents a refresh."""
        self.values[self.account]["next_sync"] = self.next_sync(dt_util.now())
        self.async_update_listeners()
        await self.run_sync()

    def next_sync(self, now: datetime) -> datetime | None:
        opts = self.entry.options
        if not opts.get("automatic", True):
            return None
        primary = schedule(now, opts)
        if primary.date() > now.date() and missing_yesterday(
            self.state.get("meters", {}), now.date()
        ):
            for hour in retry_hours(primary, opts):
                slot = (primary - DAY).replace(hour=hour)
                if slot > now:
                    return slot
        return primary

    async def run_sync(self, full: bool = False, manual: bool = False) -> None:
        """Keep scheduled and button requests tied to the entry lifetime."""
        await self.entry.async_create_background_task(
            self.hass, self.sync(full=full, manual=manual), "GMG sync"
        )

    def history_log(self, es: str, en: str, level: int = logging.INFO) -> None:
        message = es if self.hass.config.language.startswith("es") else en
        _LOGGER.log(level, "GMG · %s", message)
        if "logbook" in self.hass.config.components:
            from homeassistant.components.logbook import async_log_entry

            async_log_entry(self.hass, "GMG", message, domain=DOMAIN)

    async def sync(self, full: bool = False, manual: bool = False) -> None:
        if (
            self.lock.locked()
            or self.state.get("next_allowed", 0) > dt_util.now().timestamp()
        ):
            if full:
                self.history_log(
                    "Importación no iniciada. Sincronización en curso o tiempo de espera activo.",
                    "Import skipped. Synchronization running or cooldown active.",
                )
            if manual:
                raise ServiceValidationError(
                    translation_domain=DOMAIN, translation_key="busy"
                )
            return
        async with self.lock:
            self.full = full
            self.batches = {}
            self.state["next_allowed"] = dt_util.now().timestamp() + 300
            if full:
                self.history_log(
                    "Iniciando importación del histórico.", "Starting history import."
                )
            try:
                await self.async_refresh()
                self.state["sync_failed"] = not self.last_update_success
                await self.store.async_save(self.state)
                if manual and not self.last_update_success:
                    raise HomeAssistantError(
                        translation_domain=DOMAIN, translation_key="sync_failed"
                    )
                if full:
                    await self.check_history()
            except asyncio.CancelledError:
                if full:
                    self.history_log(
                        "Importación interrumpida.",
                        "History import interrupted.",
                        logging.WARNING,
                    )
                raise
            except Exception as err:
                if full:
                    reason = type(self.last_exception or err).__name__
                    self.history_log(
                        f"Importación con errores ({reason}).",
                        f"History import failed ({reason}).",
                        logging.ERROR,
                    )
                if manual and not isinstance(err, HomeAssistantError):
                    raise HomeAssistantError(
                        translation_domain=DOMAIN, translation_key="sync_failed"
                    ) from None
                raise
            finally:
                self.full = False
                self.batches = {}

    async def check_history(self) -> None:
        if not self.entry.options.get("statistics", False):
            self.history_log(
                "Histórico actualizado en caché. Importación de estadísticas desactivada.",
                "History cached. Statistics import disabled.",
            )
            return
        if "recorder" not in self.hass.config.components:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="recorder"
            )
        if not self.batches:
            self.history_log(
                "Sin lecturas válidas de agua para importar.",
                "No valid water readings to import.",
                logging.WARNING,
            )
            return
        from .statistics import verify

        try:
            count, start, end = await verify(self.hass, self.batches)
        except Exception as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="verify"
            ) from err
        n = len(self.batches)
        self.history_log(
            f"Importación correcta. {count} registros verificados en {n} series ({start} – {end}).",
            f"History import successful. Verified {count} rows across {n} series ({start} – {end}).",
        )

    def publish(self) -> None:
        if "recorder" in self.hass.config.components and self.entry.options.get(
            "statistics", False
        ):
            from .statistics import publish

            previous = self.state.get("rates", {})
            batches = publish(
                self.hass,
                self.state.get("meters", {}),
                self.entry.options.get("rates", {}),
                previous_rates=previous,
            )
            if self.full:
                self.batches = batches
            self.state["published"] = True
            # Keep the last published schedule for supplies excluded from this sync.
            published = dict(previous)
            for meter in self.state.get("meters", {}).values():
                if meter["water"] and any(
                    row[0] is not None for row in meter["rows"].values()
                ):
                    group = meter["group"]
                    published.pop(group, None)
                    if schedule := self.entry.options.get("rates", {}).get(group):
                        published[group] = schedule
            self.state["rates"] = published

    async def _async_update_data(self) -> Inventory:
        try:
            fresh = await self.download()
        except AuthError as err:
            raise ConfigEntryAuthFailed(
                translation_domain=DOMAIN, translation_key="auth"
            ) from err
        except RateLimited as err:
            self.state["next_allowed"] = dt_util.now().timestamp() + retry_seconds(
                err.retry_after
            )
            self.state["limited_until"] = self.state["next_allowed"]
            raise UpdateFailedUnreachable(
                translation_domain=DOMAIN, translation_key="limited"
            ) from err
        except (TemporaryError, TimeoutError) as err:
            raise UpdateFailedUnreachable(
                translation_domain=DOMAIN, translation_key="offline"
            ) from err
        except ApiError as err:
            raise UpdateFailed(
                translation_domain=DOMAIN, translation_key="invalid"
            ) from err
        self.state.update(
            Cache(
                groups=self.entry.options.get("groups", []),
                meters=fresh,
                last=dt_util.now().timestamp(),
            )
        )
        self.derive()
        self.publish()
        return fresh

    async def download(self) -> Inventory:
        today = dt_util.now().date()
        opts = self.entry.options
        account = self.account
        old = {**self.state.get("inactive", {}), **self.state.get("meters", {})}
        fresh: Inventory = {}
        meters = await self.client.discover()
        if key(self.client.account) != account:
            raise AuthError()
        self.state["catalog"] = {identity(account, m)[0]: m.name for m in meters}
        for m in meters:
            group, k = identity(account, m)
            if opts.get("groups") and group not in opts["groups"]:
                continue
            rows: Rows = old[k]["rows"].copy() if k in old else {}
            last = max(
                (date.fromisoformat(d) for d, r in rows.items() if r[0] is not None),
                default=None,
            )
            days = opts.get("days", 365)
            start = today - (days - 1) * DAY
            if opts.get("since"):
                start = date.fromisoformat(opts["since"])
            if last and not self.full:
                start = min(today - 13 * DAY, last)
            if m.billing_date and today - 366 * DAY <= m.billing_date <= today:
                if m.billing_date.isoformat() not in rows:
                    start = min(start, m.billing_date)
            for i, (a, b) in enumerate(blocks(start, today)):
                if i:
                    await asyncio.sleep(2)
                batch = await self.client.daily(m, a, b)
                for r in batch.readings:
                    ds = r.day.isoformat()
                    if r.value is not None:
                        rows[ds] = [
                            str(r.value),
                            str(r.consumption) if r.consumption is not None else None,
                            r.kind,
                        ]
                    elif ds not in rows:
                        rows[ds] = [None, None, None]
            hours = old[k]["hours"] if k in old else []
            if m.hourly:
                latest = max(
                    (d for d, r in rows.items() if r[0] is not None and d < str(today)),
                    default=None,
                )
                if latest and (not hours or hours[0] != latest or self.full):
                    values = await self.client.hourly(m, date.fromisoformat(latest))
                    hours = [
                        latest,
                        [
                            [label, str(v), str(x) if x is not None else None]
                            for label, v, x in values
                        ],
                    ]
            unit = m.unit or batch.unit
            water = (
                unit.lower().replace("³", "3").replace("^", "").strip() == "m3"
                and "agua" in m.name.lower()
            )
            fresh[k] = Snapshot(
                group=group,
                serial=m.serial,
                name=m.name,
                water=water,
                unit="m³" if water else unit,
                hours=hours,
                hourly=m.hourly,
                billing_date=m.billing_date.isoformat() if m.billing_date else None,
                billing_value=str(m.billing_value)
                if m.billing_value is not None
                else None,
                planned=m.planned.isoformat() if m.planned else None,
                rows=rows,
            )
        if not fresh:
            raise ApiError()
        # Include filtered supplies. An incomplete download never authorizes removal.
        self.present = {item for meter in meters for item in identity(account, meter)}
        self.state["inactive"] = {k: v for k, v in old.items() if k not in fresh}
        return fresh

    def derive(self) -> None:
        today = dt_util.now().date()
        cache = self.state.get("meters", {})
        opts = self.entry.options
        last = self.state.get("last")
        self.values = {
            self.account: dict(
                last_sync=dt_util.utc_from_timestamp(last) if last else None,
                next_sync=self.next_sync(dt_util.now()),
                count=len(cache),
            )
        }
        groups: dict[str, list[Snapshot]] = {}
        for k, m in cache.items():
            groups.setdefault(m["group"], []).append(m)
            points = list(series(m["rows"]))
            out: Values = dict(
                hourly=m["hourly"],
                billing_value=m["billing_value"],
                billing_date=date.fromisoformat(m["billing_date"])
                if m["billing_date"]
                else None,
            )
            self.values[k] = out
            if (
                m.get("hours")
                and isinstance(samples := m["hours"][1], list)
                and samples
            ):
                out["hourly_usage"] = samples[-1][2]
            if points:
                d, v, delta, _ = points[-1]
                kind = m["rows"][d.isoformat()][2]
                out.update(
                    reading=v,
                    reading_date=d,
                    age=(today - d).days,
                    kind=kind,
                    estimated=kind in ("ESTIMADA", "ESTIMACION") if kind else None,
                    daily=delta
                    if len(points) > 1 and d - points[-2][0] == DAY
                    else None,
                )
                for label, prefix in (("month", 7), ("year", 4)):
                    vals = [
                        x
                        for day, _, x, _ in points
                        if str(day)[:prefix] == str(today)[:prefix] and x is not None
                    ]
                    out[label] = sum(vals) if vals else None
        for g, items in groups.items():
            self.values[g] = invoice(items, opts.get("rates", {}).get(g, {}), today)
