from homeassistant.components.button import ButtonDeviceClass, ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import Coordinator, GMGConfigEntry
from .entity import Entity, register
from .models import Snapshot

PARALLEL_UPDATES = 1


class Button(Entity, ButtonEntity):
    def __init__(
        self, c: Coordinator, k: str, label: str, info: DeviceInfo, m: Snapshot | None
    ) -> None:
        super().__init__(c, k, label, info)
        if label == "update":
            self._attr_device_class = ButtonDeviceClass.UPDATE

    async def async_press(self) -> None:
        await self.coordinator.run_sync(full=self.label == "history", manual=True)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GMGConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    register(
        hass, entry, async_add_entities, Button, {"account": ["update", "history"]}
    )
