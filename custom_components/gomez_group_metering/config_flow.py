"""Account, sync preferences and dated tariffs."""

from collections.abc import Mapping
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

import probatio as vol
from homeassistant import config_entries
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.core import callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import selector as sel
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from .api import ApiError, AuthError, Client, PasswordExpired, RateLimited
from .billing import DOMAIN, key
from .coordinator import GMGConfigEntry, handoff
from .naming import labels

type Form = dict[str, Any]


def preferences(o: Mapping[str, Any]) -> dict[Any, Any]:
    return {
        vol.Required("automatic", default=o.get("automatic", True)): bool,
        vol.Required("clock", default=o.get("clock", "05:30:00")): sel.TimeSelector(),
        vol.Required("retry_count", default=o.get("retry_count", 0)): vol.All(
            vol.Coerce(int), vol.Range(min=0, max=23)
        ),
        vol.Required("retry_hours", default=o.get("retry_hours", 6)): vol.All(
            vol.Coerce(int), vol.Range(min=1, max=23)
        ),
        vol.Required("statistics", default=o.get("statistics", False)): bool,
        vol.Required("days", default=o.get("days", 365)): vol.All(
            vol.Coerce(int), vol.Range(min=1, max=1827)
        ),
        vol.Optional(
            "since", description={"suggested_value": o.get("since")}
        ): sel.DateSelector(),
    }


def valid(data: Form) -> bool:
    now = dt_util.now().date()
    return (
        not data.get("since")
        or 0 <= (now - date.fromisoformat(data["since"])).days <= 1826
    )


class Flow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: GMGConfigEntry) -> Options:
        return Options()

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: Form | None = None
    ) -> ConfigFlowResult:
        return await self.login(user_input, "reauth_confirm")

    async def async_step_user(self, user_input: Form | None = None) -> ConfigFlowResult:
        return await self.login(user_input, "user")

    async def async_step_reconfigure(
        self, user_input: Form | None = None
    ) -> ConfigFlowResult:
        return await self.login(user_input, "reconfigure")

    async def login(self, data: Form | None, step: str) -> ConfigFlowResult:
        errors = {}
        if data:
            client = Client(async_get_clientsession(self.hass), **data)
            try:
                await client._authorize()
                if client.account is None:
                    raise ApiError()
            except PasswordExpired:
                errors["base"] = "expired"
            except AuthError:
                errors["base"] = "invalid_auth"
            except RateLimited:
                errors["base"] = "limited"
            except ApiError:
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(key(client.account))
                if step != "user":
                    self._abort_if_unique_id_mismatch(reason="wrong_account")
                    handoff(self.hass, key(client.account), client)
                    return self.async_update_reload_and_abort(
                        self._get_reauth_entry()
                        if step == "reauth_confirm"
                        else self._get_reconfigure_entry(),
                        data_updates=data,
                    )
                self._abort_if_unique_id_configured()
                self.credentials = data
                self.client = client
                return await self.async_step_settings()
        return self.async_show_form(
            step_id=step,
            data_schema=vol.Schema(
                {
                    vol.Required("username"): str,
                    vol.Required(vol.Secret("password")): str,
                }
            ),
            errors=errors,
        )

    async def async_step_settings(
        self, user_input: Form | None = None
    ) -> ConfigFlowResult:
        if user_input and valid(user_input):
            handoff(self.hass, key(self.client.account), self.client)
            return self.async_create_entry(
                title="Gómez Group Metering", data=self.credentials, options=user_input
            )
        return self.async_show_form(
            step_id="settings",
            data_schema=vol.Schema(preferences({})),
            errors={"base": "invalid_date"} if user_input else {},
        )


def parse_amounts(data: Form) -> list[str] | None:
    try:
        values = [Decimal(data[k].replace(",", ".")) for k in ("price", "fixed")]
    except InvalidOperation:
        return None
    if all(v.is_finite() and 0 <= v <= 100000 for v in values):
        return list(map(str, values))
    return None


class Options(config_entries.OptionsFlowWithReload):
    config_entry: GMGConfigEntry
    replacement: tuple[str, list[str]] | None

    async def async_step_init(self, user_input: Form | None = None) -> ConfigFlowResult:
        if self.config_entry.state != config_entries.ConfigEntryState.LOADED:
            return self.async_abort(reason="not_loaded")
        steps = ["settings", "tariff"]
        if self.config_entry.options.get("rates"):
            steps.extend(["edit_tariff", "delete_tariff"])
        return self.async_show_menu(step_id="init", menu_options=steps)

    def finish(self, options: Form) -> ConfigFlowResult:
        entry = self.config_entry
        if options != entry.options:
            handoff(self.hass, entry.unique_id, entry.runtime_data.client)
        return self.async_create_entry(title="", data=options)

    def choices(self, water: bool = False) -> dict[str, str]:
        c = self.config_entry.runtime_data
        catalog = c.state.get("catalog", {}) | {
            m["group"]: m["name"] for m in c.data.values()
        }
        choices = labels(catalog, "billing", self.hass.config.language)
        water_groups = {m["group"] for m in c.data.values() if m["water"]}
        registry = dr.async_get(self.hass)
        result = {}
        for k, title in choices.items():
            if water and k not in water_groups:
                continue
            device = registry.async_get(c.devices[k]) if k in c.devices else None
            result[k] = (device.name_by_user if device else None) or title
        return result

    async def async_step_settings(
        self, user_input: Form | None = None
    ) -> ConfigFlowResult:
        opts = dict(self.config_entry.options)
        if user_input:
            user_input = dict(user_input)
            if user_input.pop("clear_since", False):
                user_input.pop("since", None)
        if user_input and valid(user_input):
            opts.pop("since", None)
            return self.finish({**opts, **user_input})
        choices = self.choices()
        for g in opts.get("groups", []):
            choices.setdefault(g, g[:6])
        fields = preferences(opts)
        if opts.get("since"):
            fields[vol.Optional("clear_since", default=False)] = bool
        if choices:
            fields[vol.Optional("groups", default=opts.get("groups", []))] = (
                sel.SelectSelector(
                    sel.SelectSelectorConfig(
                        multiple=True,
                        options=[
                            sel.SelectOptionDict(value=k, label=v)
                            for k, v in choices.items()
                        ],
                    )
                )
            )
        return self.async_show_form(
            step_id="settings",
            data_schema=vol.Schema(fields),
            errors={"base": "invalid_date"} if user_input else {},
        )

    async def async_step_tariff(
        self, user_input: Form | None = None
    ) -> ConfigFlowResult:
        choices = self.choices(True)
        if not choices:
            return self.async_abort(reason="no_water")
        opts = dict(self.config_entry.options)
        rates = {g: dict(v) for g, v in opts.get("rates", {}).items()}
        if user_input:
            g = user_input["group"]
            d = user_input["effective"]
            amounts = parse_amounts(user_input)
            if amounts is not None:
                rates.setdefault(g, {})[d] = amounts
                return self.finish({**opts, "rates": rates})
        history = "\n".join(
            f"{choices.get(g, g[:6])} · {d} · {p} €/m³ · {f} €/mes"
            for g, v in rates.items()
            for d, (p, f) in sorted(v.items())
        )
        return self.async_show_form(
            step_id="tariff",
            description_placeholders={"history": history or "—"},
            data_schema=vol.Schema(
                {
                    vol.Required("group"): vol.In(choices),
                    vol.Required("effective"): sel.DateSelector(),
                    vol.Required("price"): str,
                    vol.Required("fixed"): str,
                }
            ),
            errors={"base": "invalid_rate"} if user_input else {},
        )

    async def async_step_edit_tariff(
        self, user_input: Form | None = None
    ) -> ConfigFlowResult:
        return await self.pick_tariff("edit_tariff", user_input)

    async def async_step_delete_tariff(
        self, user_input: Form | None = None
    ) -> ConfigFlowResult:
        return await self.pick_tariff("delete_tariff", user_input)

    async def pick_tariff(self, step: str, data: Form | None) -> ConfigFlowResult:
        if data is None:
            self.saved_rates = self.config_entry.options["rates"]
            self.saved_labels = self.choices(True)
        choices = {
            f"{group}:{day}": f"{self.saved_labels[group]} · {day} · {price} €/m³ · {fixed} €/mes"
            for group, schedule in self.saved_rates.items()
            if group in self.saved_labels
            for day, (price, fixed) in sorted(schedule.items())
        }
        if not choices:
            return self.async_abort(reason="no_water")
        if data is None:
            return self.async_show_form(
                step_id=step,
                data_schema=vol.Schema({vol.Required("rate"): vol.In(choices)}),
            )
        self.group, self.day = data["rate"].split(":")
        self.label = choices[data["rate"]]
        if step == "delete_tariff":
            self.replacement = None
            return await self.async_step_confirm_tariff()
        return await self.async_step_change_tariff()

    async def async_step_change_tariff(
        self, user_input: Form | None = None
    ) -> ConfigFlowResult:
        schedule = self.saved_rates[self.group]
        price, fixed = schedule[self.day]
        errors = {}
        if user_input:
            day = user_input["effective"]
            amounts = parse_amounts(user_input)
            if day != self.day and day in schedule:
                errors["effective"] = "duplicate_date"
            elif amounts is None:
                errors["base"] = "invalid_rate"
            else:
                self.replacement = (day, amounts)
                if self.day == min(schedule) and day > self.day:
                    return await self.async_step_confirm_tariff()
                return self.save_tariff()
        return self.async_show_form(
            step_id="change_tariff",
            description_placeholders={"rate": self.label},
            data_schema=vol.Schema(
                {
                    vol.Required("effective", default=self.day): sel.DateSelector(),
                    vol.Required("price", default=price): str,
                    vol.Required("fixed", default=fixed): str,
                }
            ),
            errors=errors,
        )

    async def async_step_confirm_tariff(
        self, user_input: Form | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            if not user_input["confirm"]:
                return self.async_abort(reason="cancelled")
            return self.save_tariff()
        step = "confirm_tariff"
        if self.replacement:
            step = "confirm_move"
        return self.async_show_form(
            step_id=step,
            description_placeholders={
                "rate": self.label,
                **({"day": self.replacement[0]} if self.replacement else {}),
            },
            data_schema=vol.Schema({vol.Required("confirm", default=False): bool}),
        )

    async def async_step_confirm_move(
        self, user_input: Form | None = None
    ) -> ConfigFlowResult:
        return await self.async_step_confirm_tariff(user_input)

    def save_tariff(self) -> ConfigFlowResult:
        opts = dict(self.config_entry.options)
        if opts.get("rates") != self.saved_rates or self.group not in self.choices(
            True
        ):
            return self.async_abort(reason="changed")
        rates = dict(self.saved_rates)
        schedule = dict(rates.pop(self.group))
        del schedule[self.day]
        if self.replacement:
            day, amounts = self.replacement
            schedule[day] = amounts
        if schedule:
            rates[self.group] = schedule
        return self.finish({**opts, "rates": rates})
