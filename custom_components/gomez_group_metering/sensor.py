from decimal import Decimal

from homeassistant.components.sensor import SensorDeviceClass as DC
from homeassistant.components.sensor import SensorEntity
from homeassistant.components.sensor import SensorStateClass as SC
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import Coordinator, GMGConfigEntry
from .entity import Entity, register
from .models import Snapshot, Value

PARALLEL_UPDATES = 0

LABELS = {
    "account": ["last_sync", "next_sync", "count"],
    "meter": [
        "hourly_usage",
        "reading",
        "daily",
        "month",
        "year",
        "reading_date",
        "age",
        "kind",
        "billing_value",
        "billing_date",
    ],
    "water": [
        "price",
        "fixed",
        "period",
        "variable",
        "accrued",
        "bill",
        "forecast",
        "remaining",
        "start",
        "planned",
    ],
    "supply": ["planned", "start", "remaining"],
}


class Sensor(Entity, SensorEntity):
    def __init__(
        self, c: Coordinator, k: str, label: str, info: DeviceInfo, m: Snapshot | None
    ) -> None:
        super().__init__(c, k, label, info)
        if m is not None and label in (
            "hourly_usage",
            "reading",
            "daily",
            "month",
            "year",
            "billing_value",
            "period",
        ):
            self._attr_native_unit_of_measurement = m["unit"]
            if m["water"]:
                self._attr_device_class = DC.WATER
                self._attr_suggested_display_precision = 3
                if label == "reading":
                    self._attr_state_class = SC.TOTAL_INCREASING
            elif m["unit"] in ("kWh", "MWh", "Wh"):
                self._attr_device_class = DC.ENERGY
                if label == "reading":
                    self._attr_state_class = SC.TOTAL_INCREASING
        elif label in ("age", "remaining"):
            self._attr_native_unit_of_measurement = "d"
            self._attr_device_class = DC.DURATION
        elif label in (
            "start",
            "planned",
            "billing_date",
            "reading_date",
        ):
            self._attr_device_class = DC.DATE
        elif label in ("last_sync", "next_sync"):
            self._attr_device_class = DC.TIMESTAMP
        elif label == "price":
            self._attr_native_unit_of_measurement = "EUR/m³"
        elif label in (
            "fixed",
            "variable",
            "accrued",
            "bill",
            "forecast",
        ):
            self._attr_native_unit_of_measurement = "EUR"
            self._attr_device_class = DC.MONETARY

    @property
    def native_value(self) -> Value:
        v = self.value
        if isinstance(v, Decimal) and self.device_class == DC.MONETARY:
            return v.quantize(Decimal("0.01"))
        return v


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GMGConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    register(hass, entry, async_add_entities, Sensor, LABELS)
