from homeassistant.components.binary_sensor import BinarySensorEntity

from .coordinator import GMGConfigEntry
from .entity import Entity, register

PARALLEL_UPDATES = 0


class Flag(Entity, BinarySensorEntity):
    def __init__(self, c, k, label, info, m):
        super().__init__(c, k, label, info)

    @property
    def is_on(self):
        return (
            self.coordinator.last_update_success
            if self.label == "success"
            else self.value
        )


async def async_setup_entry(hass, entry: GMGConfigEntry, async_add_entities):
    register(
        hass,
        entry,
        async_add_entities,
        Flag,
        {"account": ["success"], "meter": ["estimated", "hourly"]},
    )
