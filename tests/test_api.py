import asyncio
import json
from datetime import date, timedelta
from decimal import Decimal
from unittest import IsolatedAsyncioTestCase
from unittest.mock import MagicMock

from custom_components.gomez_group_metering.api import (
    DOMAIN,
    ApiError,
    AuthError,
    Client,
    PasswordExpired,
    RateLimited,
    TemporaryError,
)

D = date(2025, 1, 1)


def reply(data=None, status=200):
    ctx = MagicMock()
    response = ctx.__aenter__.return_value
    response.status = status
    response.headers = {"Retry-After": "60"}
    response.read.return_value = json.dumps({"data": data}).encode()
    return ctx


def tokens(n):
    return reply(
        dict(
            accessToken=f"mock-access-{n}",
            refreshToken=f"mock-refresh-{n}",
            expiresIn=18000,
            userId=13,
        )
    )


class TestClient(IsolatedAsyncioTestCase):
    def setUp(self):
        session = MagicMock()
        self.request = session.request
        self.client = Client(session, "demo", "example")
        self.brand = reply(dict(domain=DOMAIN, brandUuid="test"))
        self.discovery = [
            self.brand,
            tokens(1),
            reply([dict(tenantId="test")]),
            reply([dict(supplyTypeId=1, supplyName="Water")]),
            reply([dict(meterId=2, consumptionUnits="m³", hasHourlyReadings=False)]),
        ]

    async def test_daily(self):
        readings = [
            dict(
                consumptionDate=str(D + timedelta(days=i)),
                readingValue=v,
                consumptionValue=c,
            )
            for i, (v, c) in enumerate([(2.001, 0), (None, 0), (2.401, 0.4)])
        ]
        self.request.side_effect = self.discovery + [
            reply(
                dict(
                    meterId=2,
                    consumptionUnits="m³",
                    hasEstimatedConsumptions=False,
                    consumptions=readings,
                )
            )
        ]
        (meter,) = await self.client.discover()
        series = await self.client.daily(meter, D, D + timedelta(days=199))
        self.assertEqual(self.request.call_args.kwargs["params"]["size"], "200")
        self.assertEqual(self.request.call_count, 6)
        a, b, c = series.readings
        self.assertEqual(a.consumption, 0)
        self.assertIsNone(b.consumption)
        self.assertEqual(c.value - a.value, Decimal("0.400"))
        with self.assertRaises(ValueError):
            await self.client.daily(meter, D, D + timedelta(days=200))

    async def test_refresh(self):
        self.request.side_effect = [
            self.brand,
            tokens(1),
            reply(status=401),
            tokens(2),
            reply([]),
        ]
        await self.client.discover()
        self.assertEqual(
            self.request.call_args.kwargs["headers"]["Authorization"],
            "Bearer mock-access-2",
        )
        self.assertEqual(self.client._tokens.refresh, "mock-refresh-2")

    async def test_parallel(self):
        self.request.side_effect = [self.brand, tokens(1), tokens(2)]
        old = await self.client._authorize()
        a, b = await asyncio.gather(*(self.client._authorize(old) for _ in range(2)))
        self.assertIs(a, b)
        self.assertEqual(self.request.call_count, 3)

    async def test_password(self):
        self.request.side_effect = [self.brand, reply(dict(expiredPassword=True))]
        with self.assertRaises(PasswordExpired):
            await self.client.discover()

    async def test_limits(self):
        for status, error in [
            (429, RateLimited),
            (503, TemporaryError),
            (401, AuthError),
            (302, ApiError),
        ]:
            self.setUp()
            self.request.side_effect = [self.brand, reply(status=status)]
            with self.assertRaises(error) as caught:
                await self.client.discover()
            if status == 429:
                self.assertEqual(caught.exception.retry_after, "60")
            self.assertEqual(self.request.call_count, 2)
            self.request.reset_mock()

    async def test_multiple(self):
        self.request.side_effect = [
            self.brand,
            tokens(1),
            reply([dict(tenantId="A"), dict(tenantId="B")]),
        ] + [
            reply([dict(supplyTypeId=3, supplyName="Water")]),
            reply([dict(meterId=8), dict(meterId=9)]),
        ] * 2
        self.assertEqual(len(set(await self.client.discover())), 4)

    async def test_hourly(self):
        self.request.side_effect = self.discovery[:-1] + [
            reply([dict(meterId=2, hasHourlyReadings=True)]),
            reply(
                dict(
                    meterId=2,
                    consumptions=[
                        dict(consumptionDate="12:00", readingValue=None),
                        dict(
                            consumptionDate="13:00", readingValue=2, consumptionValue=0
                        ),
                    ],
                )
            ),
        ]
        (m,) = await self.client.discover()
        assert (await self.client.hourly(m, D))[0][2] == 0
        assert "to" not in self.request.call_args.kwargs["params"]

    async def test_duplicate(self):
        r = dict(consumptionDate=str(D), readingValue=1)
        self.request.side_effect = self.discovery + [
            reply(
                dict(
                    meterId=2,
                    consumptions=[r, r],
                    consumptionUnits="m³",
                    hasEstimatedConsumptions=False,
                )
            )
        ]
        (m,) = await self.client.discover()
        with self.assertRaises(ApiError):
            await self.client.daily(m, D, D)

    async def test_login_headers_and_privacy(self):
        self.request.side_effect = self.discovery
        (m,) = await self.client.discover()
        public, login, *queries = self.request.call_args_list
        assert "Authorization" not in public.kwargs["headers"]
        assert login.kwargs["headers"]["x-brand-uuid"] == "test"
        assert login.kwargs["json"]["appId"] == login.kwargs["headers"]["X-App-Origin"]
        assert all(
            q.args[0] == "GET" and not q.kwargs["allow_redirects"] for q in queries
        )
        assert "example" not in repr(self.client)
        assert "test" not in repr(m)
        issued = self.client._tokens
        assert issued.access == "mock-access-1"
        assert issued.refresh == "mock-refresh-1"
        for value in (issued.access, issued.refresh):
            assert value not in repr(issued)
            assert value not in repr(self.client)
        with self.assertRaises(ValueError):
            await self.client.hourly(m, D)

    async def test_denied_refresh_falls_back_once(self):
        self.request.side_effect = [
            self.brand,
            tokens(1),
            reply(status=401),
            reply(status=401),
            tokens(2),
            reply(status=401),
        ]
        with self.assertRaises(AuthError):
            await self.client.discover()
        assert self.request.call_count == 6

    async def test_bad_path(self):
        self.request.side_effect = [self.brand, tokens(1), reply([{"tenantId": ".."}])]
        with self.assertRaises(ApiError):
            await self.client.discover()
        assert self.request.call_count == 3

    async def test_invalid_inputs(self):
        from custom_components.gomez_group_metering.api import day

        with self.assertRaises(ApiError):
            day("invalid")
        malformed = reply()
        malformed.__aenter__.return_value.read.return_value = b"{"
        self.request.side_effect = [TimeoutError(), malformed]
        with self.assertRaises(TemporaryError):
            await self.client.discover()
        with self.assertRaisesRegex(ApiError, "Invalid JSON"):
            await self.client.discover()

    async def test_login_without_account_id(self):
        self.request.side_effect = [
            self.brand,
            reply(dict(accessToken="demo", refreshToken="demo", expiresIn=600)),
        ]
        await self.client._authorize()
        self.assertIsNone(self.client.account)

    async def test_invalid_supply(self):
        self.request.side_effect = self.discovery[:3] + [
            reply([{"supplyTypeId": None}])
        ]
        with self.assertRaises(ApiError):
            await self.client.discover()
        self.assertEqual(self.request.call_count, 4)

    async def test_invalid_payload(self):
        self.request.side_effect = [reply({})]
        with self.assertRaises(ApiError):
            await self.client.discover()
