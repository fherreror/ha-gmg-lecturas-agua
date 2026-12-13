"""Explicit allowlist only."""

from .coordinator import GMGConfigEntry


async def async_get_config_entry_diagnostics(hass, entry: GMGConfigEntry):
    c = entry.runtime_data
    return {
        "meters": len(c.data),
        "last_update_success": c.last_update_success,
        "automatic": entry.options.get("automatic", True),
        "statistics": entry.options.get("statistics", False),
    }
