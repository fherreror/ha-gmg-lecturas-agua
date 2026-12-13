from typing import cast

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import Coordinator, GMGConfigEntry
from .entity import Entity, register
from .models import Snapshot

PARALLEL_UPDATES = 0


class Flag(Entity, BinarySensorEntity):
    def __init__(
        self, c: Coordinator, k: str, label: str, info: DeviceInfo, m: Snapshot | None
    ) -> None:
        super().__init__(c, k, label, info)

    @property
    def is_on(self) -> bool | None:
        return (
            self.coordinator.last_update_success
            if self.label == "success"
            else cast(bool | None, self.value)
        )


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GMGConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    register(
        hass,
        entry,
        async_add_entities,
        Flag,
        {"account": ["success"], "meter": ["estimated", "hourly"]},
    )
