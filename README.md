# Gómez Group Metering

![Meter](custom_components/gomez_group_metering/brand/icon.png)

[Español](README.es.md) · [Changes](CHANGELOG.md) · [Security](SECURITY.md)

Unofficial read-only Home Assistant integration for the Gómez Group Metering owner portal.
Beta for Core 2026.11.0 or later. The undocumented portal API can change.
Use only your own authorized account. No affiliation with the provider.

## Install

1. In HACS / Marketplace open the custom repositories menu.
2. Add `https://github.com/fherreror/ha-gmg-lecturas-agua` as an integration.
3. Download the beta when available, restart Core, then add Gómez Group Metering under Settings → Devices & services.
4. Sign in with your owner credentials. Renew expired passwords directly in the portal.

Before the first published version the default branch may not be installable.
For a development checkout copy only the gomez_group_metering folder inside custom_components into Home Assistant's custom_components folder.

## Synchronization

The account updates at 05:30 local time by default. Change the time or disable automatic updates in Options.
The ordinary button reviews at least 14 days. The history button retrieves the configured range in blocks of 200 days.
Allow five minutes between attempts. History defaults to 365 days. A custom start date overrides the day count.
An empty supply selection includes future supplies. Select individual supplies after the first successful sync.
The local cache survives restarts. A provider outage can leave old values visible. Check the last successful sync and reading age.
Use the reauthentication prompt if the credentials expire.

## Energy and costs

Enable external statistics with Recorder active. Select the water series starting with
`gomez_group_metering:water_` in Energy, once per meter. Do not select the live counter or an old scraper for the same usage.
Daily readings are assigned to local midnight. Missing readings stay unknown.
An increase after a gap belongs to the whole interval and appears on the next recorded date.
Monthly and annual totals cover cached dates only. Synchronize more history after widening the range.

Under Options → Tariff, choose the supply, effective date, tax-inclusive EUR/m³ and monthly fee.
A matching date replaces the previous rate. Previous dates without rates have no cost.
The fixed charge accrues once per supply, divided by calendar days. Variable cost uses metered differences.
Use the cost series for the whole supply once, without an additional price calculation.
Forecasts use the observed mean and planned billing date. These estimates can differ from invoices.
They require a valid billing baseline. Other units and hourly meters need field validation.
Hourly support retrieves only the last available completed day, without hourly polling.

## Development

See [contributing](CONTRIBUTING.md). The API tests use simulated accounts.
MIT licensed. No stable release yet.
