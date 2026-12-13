"""Read-only client. The caller owns the aiohttp session."""

import asyncio
import json
from datetime import date
from decimal import Decimal
from time import monotonic
from typing import Any, cast
from urllib.parse import quote

import aiohttp

from .models import Meter, Reading, Series, Tokens

BASE = "https://ggm-cp-app.niceflower-b5d5cd88.spaincentral.azurecontainerapps.io"
APP = "F301EC37-BC03-43CF-94C8-4AD8FCADBFBE"
DOMAIN = "abonados.gomezgroupmetering.com"


class ApiError(Exception):
    """Unexpected response."""


class AuthError(ApiError):
    """Authentication required."""


class PasswordExpired(AuthError):
    pass


class TemporaryError(ApiError):
    pass


class RateLimited(TemporaryError):
    def __init__(self, retry_after: str | None) -> None:
        self.retry_after = retry_after
        super().__init__("HTTP 429")


def require(ok: object) -> None:
    if not ok:
        raise ApiError("Unexpected response structure")


def number(value: Any) -> Decimal | None:
    if value is None:
        return None
    require(type(value) in (int, Decimal))
    result = Decimal(value)
    require(result.is_finite())
    return result


def day(value: Any) -> date | None:
    if value is None:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError, TypeError:
        raise ApiError("Invalid date") from None


def records(data: Any) -> list[dict[str, Any]]:
    require(isinstance(data, list) and all(isinstance(x, dict) for x in data))
    return cast(list[dict[str, Any]], data)


class Client:
    def __init__(
        self, session: aiohttp.ClientSession, username: str, password: str
    ) -> None:
        self._session = session
        self._login = dict(
            username=username.strip(), password=password.strip(), appId=APP
        )
        self._lock = asyncio.Lock()
        self._tokens: Tokens | None = None
        self._brand: str | None = None
        self._meters: set[Meter] = set()
        self.account: int | None = None

    async def _request(
        self,
        path: str,
        *,
        token: Tokens | None = None,
        body: dict[str, str] | None = None,
        params: dict[str, str] | None = None,
    ) -> Any:
        headers = {
            "X-App-Origin": APP,
            "X-GGM-Origin-Channel": "WEB",
            "Accept": "application/json",
        }
        if self._brand:
            headers["x-brand-uuid"] = self._brand
        if token:
            headers["Authorization"] = "Bearer " + token.access
        try:
            async with self._session.request(
                "POST" if body is not None else "GET",
                BASE + path,
                headers=headers,
                json=body,
                params=params,
                allow_redirects=False,
                timeout=aiohttp.ClientTimeout(total=18, connect=6),
            ) as response:
                status = response.status
                if status == 401:
                    raise AuthError()
                if status == 429:
                    raise RateLimited(response.headers.get("Retry-After"))
                if status >= 500 or status == 408:
                    raise TemporaryError(f"HTTP {status}")
                if status != 200:
                    raise ApiError(f"HTTP {status}")
                result = json.loads(await response.read(), parse_float=Decimal)
        except aiohttp.ClientError, TimeoutError:
            raise TemporaryError("Connection failed") from None
        except ValueError, UnicodeError:
            raise ApiError("Invalid JSON") from None
        require(isinstance(result, dict) and "data" in result)
        return result["data"]

    async def _authorize(self, rejected: Tokens | None = None) -> Tokens:
        async with self._lock:
            old = self._tokens
            if old and old is not rejected and monotonic() < old.expires - 300:
                return old
            if not self._brand:
                data = await self._request(
                    "/api/public/branding", params={"domain": DOMAIN}
                )
                require(isinstance(data, dict) and data.get("domain") == DOMAIN)
                require(isinstance(data.get("brandUuid"), str) and data["brandUuid"])
                self._brand = data["brandUuid"]
            if old:
                try:
                    data = await self._request(
                        "/auth/refresh",
                        token=old,
                        body={"accessToken": old.access, "refreshToken": old.refresh},
                    )
                except AuthError:
                    self._tokens = old = None
            if not old:
                data = await self._request("/auth/login", body=self._login)
            require(isinstance(data, dict))
            if data.get("expiredPassword"):
                self._tokens = None
                raise PasswordExpired()
            require(
                all(
                    isinstance(data.get(k), str) and data[k]
                    for k in ("accessToken", "refreshToken")
                )
            )
            require(type(data.get("expiresIn")) is int and data["expiresIn"] > 0)
            if type(data.get("userId")) is int:
                self.account = data["userId"]
            self._tokens = Tokens(
                data["accessToken"],
                data["refreshToken"],
                monotonic() + data["expiresIn"],
            )
            return self._tokens

    async def _get(self, path: str, params: dict[str, str] | None = None) -> Any:
        token = await self._authorize()
        try:
            return await self._request(path, token=token, params=params)
        except AuthError:
            token = await self._authorize(token)
            return await self._request(path, token=token, params=params)

    async def discover(self) -> list[Meter]:
        found = []
        for tenant in records(await self._get("/tenant/list")):
            tid = tenant.get("tenantId")
            if not isinstance(tid, str) or tid in ("", ".", ".."):
                raise ApiError("Invalid property")
            path = "/tenant/" + quote(tid, safe="") + "/supplies"
            for supply in records(await self._get(path)):
                sid = supply.get("supplyTypeId")
                if type(sid) is not int or not isinstance(
                    supply.get("supplyName"), str
                ):
                    raise ApiError("Invalid supply")
                for row in records(await self._get(f"{path}/{sid}/meters")):
                    require(type(row.get("meterId")) is int)
                    found.append(
                        Meter(
                            tid,
                            sid,
                            row["meterId"],
                            supply["supplyName"],
                            row.get("consumptionUnits"),
                            row.get("hasHourlyReadings") is True,
                            day(row.get("lastReadingDate")),
                            number(row.get("lastReadingValue")),
                            day(supply.get("readingPlannedDate")),
                            row["serialNumber"]
                            if isinstance(row.get("serialNumber"), str)
                            else None,
                        )
                    )
        self._meters = set(found)
        return found

    async def daily(self, meter: Meter, start: date, end: date) -> Series:
        if meter not in self._meters or not 0 <= (end - start).days < 200:
            raise ValueError("Select a discovered meter and 1 to 200 dates")
        path = f"/tenant/{quote(meter.tenant, safe='')}/supplies/{meter.supply}/consumptions/daily"
        data = await self._get(
            path,
            {
                "meterId": str(meter.identifier),
                "frequency": "DAY",
                "from": start.isoformat(),
                "to": end.isoformat(),
                "estimateGaps": "false",
                "page": "0",
                "size": str((end - start).days + 1),
                "sort": "consumptionDate,asc",
            },
        )
        require(
            isinstance(data, dict) and str(data.get("meterId")) == str(meter.identifier)
        )
        require(isinstance(data.get("consumptionUnits"), str))
        require(type(data.get("hasEstimatedConsumptions")) is bool)
        rows: dict[date, Reading] = {}
        for row in records(data.get("consumptions")):
            d = day(row.get("consumptionDate"))
            if (
                d is None
                or not start <= d <= end
                or d in rows
                or "readingValue" not in row
            ):
                raise ApiError("Unexpected response structure")
            value = number(row["readingValue"])
            usage = None if value is None else number(row.get("consumptionValue"))
            rows[d] = Reading(d, value, usage, row.get("readingType"))
        return Series(
            data["consumptionUnits"],
            data["hasEstimatedConsumptions"],
            tuple(rows[d] for d in sorted(rows)),
        )

    async def hourly(
        self, meter: Meter, when: date
    ) -> list[tuple[str, Decimal, Decimal | None]]:
        """One selected day. Preserve provider time labels until timezone is verified."""
        if meter not in self._meters or not meter.hourly:
            raise ValueError("Hourly readings unavailable")
        path = f"/tenant/{quote(meter.tenant, safe='')}/supplies/{meter.supply}/consumptions/hourly"
        data = await self._get(
            path,
            {
                "meterId": str(meter.identifier),
                "from": when.isoformat(),
                "estimateGaps": "false",
                "page": "0",
                "size": "24",
                "sort": "consumptionDate,asc",
            },
        )
        require(
            isinstance(data, dict) and str(data.get("meterId")) == str(meter.identifier)
        )
        result = []
        for row in records(data.get("consumptions")):
            value = number(row.get("readingValue"))
            require(isinstance(row.get("consumptionDate"), str))
            if value is not None:
                result.append(
                    (row["consumptionDate"], value, number(row.get("consumptionValue")))
                )
        return result
