"""Explicit allowlist only."""

from homeassistant.core import HomeAssistant

from .coordinator import GMGConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: GMGConfigEntry
) -> dict[str, int | bool]:
    c = entry.runtime_data
    return {
        "meters": len(c.data),
        "last_update_success": c.last_update_success,
        "automatic": entry.options.get("automatic", True),
        "statistics": entry.options.get("statistics", False),
    }
