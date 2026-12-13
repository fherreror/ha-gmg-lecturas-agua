"""Account, sync preferences and dated tariffs."""

from datetime import date
from decimal import Decimal, InvalidOperation

import probatio as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import selector as sel
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from .api import ApiError, AuthError, Client, PasswordExpired, RateLimited
from .billing import DOMAIN, key
from .naming import labels


def preferences(o):
    return {
        vol.Required("automatic", default=o.get("automatic", True)): bool,
        vol.Required("clock", default=o.get("clock", "05:30:00")): sel.TimeSelector(),
        vol.Required("statistics", default=o.get("statistics", False)): bool,
        vol.Required("days", default=o.get("days", 365)): vol.All(
            vol.Coerce(int), vol.Range(min=1, max=1827)
        ),
        vol.Optional(
            "since", description={"suggested_value": o.get("since")}
        ): sel.DateSelector(),
    }


def valid(data):
    now = dt_util.now().date()
    return (
        not data.get("since")
        or 0 <= (now - date.fromisoformat(data["since"])).days <= 1826
    )


class Flow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return Options()

    async def async_step_reauth(self, entry_data):
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None):
        return await self.login(user_input, True)

    async def async_step_user(self, user_input=None):
        return await self.login(user_input, False)

    async def login(self, data, reauth):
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
                if reauth:
                    self._abort_if_unique_id_mismatch()
                    return self.async_update_reload_and_abort(
                        self._get_reauth_entry(), data_updates=data
                    )
                self._abort_if_unique_id_configured()
                self.credentials = data
                self.client = client
                return await self.async_step_settings()
        return self.async_show_form(
            step_id="reauth_confirm" if reauth else "user",
            data_schema=vol.Schema(
                {
                    vol.Required("username"): str,
                    vol.Required(vol.Secret("password")): str,
                }
            ),
            errors=errors,
        )

    async def async_step_settings(self, user_input=None):
        if user_input and valid(user_input):
            self.hass.data.setdefault(DOMAIN, {})[key(self.client.account)] = (
                self.client
            )
            return self.async_create_entry(
                title="Gómez Group Metering", data=self.credentials, options=user_input
            )
        return self.async_show_form(
            step_id="settings",
            data_schema=vol.Schema(preferences({})),
            errors={"base": "invalid_date"} if user_input else {},
        )


class Options(config_entries.OptionsFlowWithReload):
    async def async_step_init(self, user_input=None):
        return self.async_show_menu(step_id="init", menu_options=["settings", "tariff"])

    def choices(self, water=False):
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

    async def async_step_settings(self, user_input=None):
        opts = dict(self.config_entry.options)
        if user_input:
            user_input = dict(user_input)
            if user_input.pop("clear_since", False):
                user_input.pop("since", None)
        if user_input and valid(user_input):
            opts.pop("since", None)
            return self.async_create_entry(title="", data={**opts, **user_input})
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
                        options=[{"value": k, "label": v} for k, v in choices.items()],
                    )
                )
            )
        return self.async_show_form(
            step_id="settings",
            data_schema=vol.Schema(fields),
            errors={"base": "invalid_date"} if user_input else {},
        )

    async def async_step_tariff(self, user_input=None):
        choices = self.choices(True)
        if not choices:
            return self.async_abort(reason="no_water")
        opts = dict(self.config_entry.options)
        rates = {g: dict(v) for g, v in opts.get("rates", {}).items()}
        if user_input:
            g = user_input["group"]
            d = user_input["effective"]
            try:
                amounts = [
                    Decimal(user_input[k].replace(",", ".")) for k in ("price", "fixed")
                ]
                if all(x.is_finite() and 0 <= x <= 100000 for x in amounts):
                    rates.setdefault(g, {})[d] = list(map(str, amounts))
                    return self.async_create_entry(
                        title="", data={**opts, "rates": rates}
                    )
            except InvalidOperation:
                pass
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
