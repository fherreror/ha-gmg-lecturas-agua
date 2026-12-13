"""Gómez Group Metering."""

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntry

from .billing import DOMAIN
from .coordinator import Coordinator, GMGConfigEntry

PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR, Platform.BUTTON]


async def async_setup_entry(hass: HomeAssistant, entry: GMGConfigEntry) -> bool:
    coordinator = Coordinator(hass, entry)
    await coordinator.start()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: GMGConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: GMGConfigEntry) -> None:
    """Forget cached readings when removing the account. Preserve Recorder data."""
    from homeassistant.helpers.storage import Store

    await Store(hass, 1, f"{DOMAIN}.{entry.entry_id}", private=True).async_remove()


async def async_remove_config_entry_device(
    hass: HomeAssistant, entry: GMGConfigEntry, device_entry: DeviceEntry
) -> bool:
    """Allow manual removal only after a successful live inventory."""
    c = getattr(entry, "runtime_data", None)
    if not c or not c.last_update_success or not c.present or c.lock.locked():
        return False
    return any(
        domain == DOMAIN
        and identifier != entry.unique_id
        and identifier not in c.present
        for domain, identifier in device_entry.identifiers
    )
