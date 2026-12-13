from collections.abc import Callable

from homeassistant.const import EntityCategory
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .billing import DOMAIN
from .coordinator import Coordinator, GMGConfigEntry
from .models import Snapshot, Value
from .naming import labels as display_labels


class Entity(CoordinatorEntity[Coordinator]):
    _attr_has_entity_name = True

    def __init__(self, c: Coordinator, k: str, label: str, info: DeviceInfo) -> None:
        super().__init__(c)
        self.k = k
        self.label = label
        self._attr_unique_id = f"{k}_{label}"
        self._attr_device_info = info
        self._attr_translation_key = label
        if label in {
            "count",
            "last_sync",
            "next_sync",
            "success",
            "kind",
            "hourly",
            "estimated",
            "age",
        }:
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
        if label in {"hourly", "kind"}:
            self._attr_entity_registry_enabled_default = False

    @property
    def value(self) -> Value:
        return self.coordinator.values.get(self.k, {}).get(self.label)

    @property
    def available(self) -> bool:
        # Local account status and retry controls survive a provider outage.
        return self.k in self.coordinator.values and (
            self.k == self.coordinator.entry.unique_id or super().available
        )


def register(
    hass: HomeAssistant,
    entry: GMGConfigEntry,
    add: AddConfigEntryEntitiesCallback,
    cls: Callable[[Coordinator, str, str, DeviceInfo, Snapshot | None], Entity],
    labels: dict[str, list[str]],
) -> None:
    c = entry.runtime_data
    registry = dr.async_get(hass)
    known: dict[str, tuple[str, str | None, str]] = {}

    @callback
    def removed(event: Event[dr.EventDeviceRegistryUpdatedData]) -> None:
        # The registry can reuse a deleted ID when a meter returns.
        for key, (_, _, device_id) in list(known.items()):
            if device_id == event.data["device_id"]:
                del known[key]
                c.devices.pop(key, None)

    entry.async_on_unload(
        hass.bus.async_listen(
            dr.EVENT_DEVICE_REGISTRY_UPDATED,
            removed,
            event_filter=callback(lambda data: data["action"] == "remove"),
        )
    )

    @callback
    def update() -> None:
        entities: list[Entity] = []

        def device(
            k: str,
            title: str,
            level: str,
            parent: str | None = None,
            m: Snapshot | None = None,
        ) -> str:
            serial = m.get("serial") if level == "meter" and m is not None else None
            info = dr.DeviceInfo(
                entry_type=None if level == "meter" else dr.DeviceEntryType.SERVICE,
                configuration_url="https://abonados.gomezgroupmetering.com",
                serial_number=serial,
                identifiers={(DOMAIN, k)},
                manufacturer="Gómez Group Metering",
                name=title,
                via_device_id=parent,
            )
            new = k not in known
            if new or known[k][:2] != (title, serial):
                c.devices[k] = registry.async_get_or_create_from_info(
                    config_entry_id=entry.entry_id, device_info=info
                ).id
                known[k] = (title, serial, c.devices[k])
                if not new:
                    return c.devices[k]
                entities.extend(
                    cls(c, k, label, info, m)
                    for label in labels.get(level, ())
                    if label != "hourly_usage" or (m is not None and m["hourly"])
                )
            return c.devices[k]

        account = device(c.account, "GMG", "account")
        catalog = c.state.get("catalog", {}) | {
            m["group"]: m["name"] for m in c.data.values()
        }
        supplies = display_labels(catalog, "billing", hass.config.language)
        meters = display_labels(
            {k: m["name"] for k, m in c.data.items()}, "meter", hass.config.language
        )
        for k, m in c.data.items():
            group = device(
                m["group"],
                supplies[m["group"]],
                "water" if m["water"] else "supply",
                account,
                m,
            )
            device(k, meters[k], "meter", group, m)
        if entities:
            add(entities)

    entry.async_on_unload(c.async_add_listener(update))
    update()
