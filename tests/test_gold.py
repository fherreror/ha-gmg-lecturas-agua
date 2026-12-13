"""Registry, repair, translation and credential lifecycle through Home Assistant."""

import json
from dataclasses import replace
from unittest.mock import AsyncMock

import pytest
from homeassistant.const import EntityCategory
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir

from custom_components.gomez_group_metering import async_remove_config_entry_device
from custom_components.gomez_group_metering.api import TemporaryError
from custom_components.gomez_group_metering.billing import DOMAIN
from custom_components.gomez_group_metering.diagnostics import (
    async_get_config_entry_diagnostics,
)
from tests.test_bronze import COMPONENT
from tests.test_config_flow import LOGIN, configure
from tests.test_config_flow import home as home
from tests.test_silver import entity, press


async def test_reconfigure(home):
    hass, client = home
    entry = await configure(hass, client)
    previous = entry.runtime_data.data
    options = dict(entry.options)
    flow = hass.config_entries.flow
    context = {"source": "reconfigure", "entry_id": entry.entry_id}
    form = await flow.async_init(DOMAIN, context=dict(context))
    assert form["step_id"] == "reconfigure"
    client.account = 55
    updated = {**LOGIN, "password": "changed"}
    assert (await flow.async_configure(form["flow_id"], updated))[
        "reason"
    ] == "wrong_account"
    assert entry.data == LOGIN
    form = await flow.async_init(DOMAIN, context=dict(context))
    client.account = 13
    assert (await flow.async_configure(form["flow_id"], updated))[
        "reason"
    ] == "reconfigure_successful"
    await hass.async_block_till_done()
    assert entry.data == updated and entry.options == options
    assert entry.runtime_data.data == previous


async def test_registry_and_diagnostics(home):
    hass, client = home
    entry = await configure(hass, client)
    c = entry.runtime_data
    registry = er.async_get(hass)
    k = next(iter(c.data))
    for platform, label in (("sensor", "kind"), ("binary_sensor", "hourly")):
        row = registry.async_get(entity(hass, platform, k, label))
        assert row.disabled_by == er.RegistryEntryDisabler.INTEGRATION
        assert row.entity_category == EntityCategory.DIAGNOSTIC
    assert (
        dr.async_get(hass).async_get(c.devices[entry.unique_id]).entry_type
        == dr.DeviceEntryType.SERVICE
    )
    with pytest.raises(ServiceValidationError) as exc:
        await press(hass, entry)
    assert exc.value.translation_key == "busy"
    assert exc.value.translation_domain == DOMAIN
    meter = (await client.discover())[0]
    client.discover = AsyncMock(return_value=[replace(meter, serial="synthetic")])
    c.state["next_allowed"] = 0
    await press(hass, entry)
    assert dr.async_get(hass).async_get(c.devices[k]).serial_number == "synthetic"
    assert "synthetic" not in json.dumps(
        await async_get_config_entry_diagnostics(hass, entry)
    )


async def test_stale_devices(home):
    hass, client = home
    entry = await configure(hass, client)
    c = entry.runtime_data
    devices = dr.async_get(hass)
    k = next(iter(c.data))
    device = devices.async_get(c.devices[k])
    account = devices.async_get(c.devices[entry.unique_id])
    assert not await async_remove_config_entry_device(hass, entry, device)
    meter = (await client.discover())[0]
    replacement = replace(meter, identifier=123)
    client.discover = AsyncMock(return_value=[replacement])
    c.state["next_allowed"] = 0
    await press(hass, entry)
    await hass.async_block_till_done()
    assert not await async_remove_config_entry_device(hass, entry, account)
    assert await async_remove_config_entry_device(hass, entry, device)
    client.discover.side_effect = TemporaryError()
    c.state["next_allowed"] = 0
    await c.scheduled(None)
    assert not await async_remove_config_entry_device(hass, entry, device)
    client.discover.side_effect = None
    c.state["next_allowed"] = 0
    await press(hass, entry)
    assert await async_remove_config_entry_device(hass, entry, device)
    devices.async_remove_device(device.id)
    await hass.async_block_till_done()
    client.discover.return_value = [meter, replacement]
    c.state["next_allowed"] = 0
    await press(hass, entry)
    await hass.async_block_till_done()
    assert len(c.data) == 2
    assert hass.states.get(entity(hass, "sensor", k, "reading")).state == "2"


async def test_recorder_repair(home):
    hass, client = home
    entry = await configure(hass, client)
    c = entry.runtime_data
    registry = ir.async_get(hass)
    issue = f"recorder_{entry.entry_id}"
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "statistics": True}
    )
    c.check_recorder(hass)
    assert registry.async_get_issue(DOMAIN, issue).translation_key == "missing_recorder"
    hass.config.components.add("recorder")
    c.check_recorder(hass)
    assert registry.async_get_issue(DOMAIN, issue) is None


def test_translations():
    source = json.loads((COMPONENT / "strings.json").read_text())
    icons = json.loads((COMPONENT / "icons.json").read_text())
    for platform, labels in icons["entity"].items():
        assert labels.keys() <= source["entity"][platform].keys()
    for lang in ("es", "en"):
        data = json.loads((COMPONENT / "translations" / f"{lang}.json").read_text())
        for part in ("exceptions", "issues"):
            assert source[part].keys() == data[part].keys()
        for platform, labels in source["entity"].items():
            for label in labels:
                assert data["entity"][platform][label]["name"]


async def test_filter_does_not_authorize_removal(home):
    hass, client = home
    entry = await configure(hass, client)
    c = entry.runtime_data
    meter = (await client.discover())[0]
    client.discover = AsyncMock(return_value=[meter, replace(meter, supply=8)])
    c.state["next_allowed"] = 0
    await press(hass, entry)
    await hass.async_block_till_done()
    first, second = c.data
    hidden = dr.async_get(hass).async_get(c.devices[second])
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "groups": [c.data[first]["group"]]}
    )
    c.state["next_allowed"] = 0
    await press(hass, entry)
    assert list(c.data) == [first]
    assert not await async_remove_config_entry_device(hass, entry, hidden)


async def test_diagnostic_opt_in_survives_reload(home):
    from custom_components.gomez_group_metering.coordinator import handoff

    hass, client = home
    entry = await configure(hass, client)
    k = next(iter(entry.runtime_data.data))
    kind = entity(hass, "sensor", k, "kind")
    er.async_get(hass).async_update_entity(kind, disabled_by=None)
    handoff(hass, entry.unique_id, client)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(kind).state == "TELELECTURA"
