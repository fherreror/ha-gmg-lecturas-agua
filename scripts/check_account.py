"""Optional local smoke test from repository root with python -m scripts.check_account."""

import asyncio
from datetime import date, timedelta
from getpass import getpass

import aiohttp

from custom_components.gomez_group_metering.api import ApiError, Client


async def run():
    async with aiohttp.ClientSession() as session:
        client = Client(session, getpass("Username: "), getpass("Password: "))
        meters = await client.discover()
        print("Meters", len(meters))
        if meters:
            data = await client.daily(
                meters[0], date.today() - timedelta(days=13), date.today()
            )
            print("Valid readings", sum(r.value is not None for r in data.readings))


if __name__ == "__main__":
    try:
        asyncio.run(run())
    except ApiError as exc:
        raise SystemExit(type(exc).__name__) from None
