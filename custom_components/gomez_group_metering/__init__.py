"""Gómez Group Metering."""

from homeassistant.const import Platform

from .coordinator import Coordinator

PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR, Platform.BUTTON]


async def async_setup_entry(hass, entry):
    entry.runtime_data = coordinator = Coordinator(hass, entry)
    await coordinator.start()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass, entry):
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass, entry):
    """Forget cached readings when removing the account. Preserve Recorder data."""
    from homeassistant.helpers.storage import Store

    from .billing import DOMAIN

    await Store(hass, 1, f"{DOMAIN}.{entry.entry_id}", private=True).async_remove()
