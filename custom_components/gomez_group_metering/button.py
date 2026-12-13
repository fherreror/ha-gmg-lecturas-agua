from homeassistant.components.button import ButtonEntity

from .coordinator import GMGConfigEntry
from .entity import Entity, register

PARALLEL_UPDATES = 1


class Button(Entity, ButtonEntity):
    def __init__(self, c, k, label, info, m):
        super().__init__(c, k, label, info)

    async def async_press(self):
        await self.coordinator.run_sync(full=self.label == "history", manual=True)


async def async_setup_entry(hass, entry: GMGConfigEntry, async_add_entities):
    register(
        hass, entry, async_add_entities, Button, {"account": ["update", "history"]}
    )
