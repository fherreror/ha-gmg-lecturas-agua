# Gómez Group Metering for Home Assistant

![Water meter](custom_components/gomez_group_metering/brand/icon.png)

[Guía completa en español](README.es.md) · [Changes](CHANGELOG.md) · [Security](SECURITY.md) · [Testing](CONTRIBUTING.md)

0.1.0-beta.1 · Home Assistant Core 2026.12.2 or later · UI setup

The minimum includes the [Core security update](SECURITY.md#core-2026122-and-json-compatibility). Check your version before installing manually.

Unofficial read-only integration for the [owner portal](https://abonados.gomezgroupmetering.com).
Discover supplies across properties, retrieve remote readings and estimate water charges.
The integration never submits readings or changes provider records. The undocumented portal API can change.

**Beta status.** Automated tests use simulated accounts and a temporary Recorder database.
Marketplace installation and a live end-to-end account test are pending.
Daily cold water readings are the reference case. Heating, other supplies and hourly readings depend on the meter and still need field validation.

## Installation

1. In HACS / Marketplace open the custom repositories menu.
2. Add `https://github.com/fherreror/ha-gmg-lecturas-agua` as an **Integration**.
3. Select version `0.1.0-beta.1`, download it and restart Home Assistant.
4. Go to **Settings → Devices & services → Add integration** and search for **Gómez Group Metering**.

For local development copy only `custom_components/gomez_group_metering` to
`/config/custom_components/gomez_group_metering` and restart. No YAML or helpers are required.

## First setup

Enter the **Username** and **Password** for the owner portal. Add one entry per account.
After validating the login, the wizard opens **Synchronization**. Initial discovery includes all properties, supplies and meters.
The first download may take longer than a routine update.

Start with the defaults and check the last reading date. Then choose the history range,
set up tariffs and enable external statistics if you plan to use the Energy dashboard.

### Synchronization

To change preferences, open **Settings → Devices & services → Gómez Group Metering → Configure → Synchronization**.

| Field | Default | Effect |
| --- | --- | --- |
| Daily update | On | One scheduled update per day. Initial setup and manual buttons still work when disabled. |
| Local update time | 05:30 | Uses the Home Assistant time zone. The provider controls publication times. |
| Import external water and cost statistics | Off | Requires Recorder. Sensors work independently of the import. |
| Initial history in days | 365 | From 1 to 1,827 days including today. Actual history may be shorter. |
| Optional start date | Empty | Overrides the day count. Choose today or up to 1,826 days ago. If a date is saved, select **Clear the start date and use the day count** and save. |
| Supplies | All | Available in Options after discovery. An empty selection includes future supplies. Selecting specific supplies restricts downloads to that list. |

The account device is **GMG**. Supplies use the Billing suffix and meters use Meter.
Use the pencil on each device to customize its name. The tariff selector follows the supply name.
After expanding the range, save and press **Synchronize history**. Shortening it does not delete imported data.
This range applies to each meter’s first download and full history sync.
With statistics enabled, saving a tariff recalculates costs from cached readings.

### Buttons and recovery

| Account button | When to use it |
| --- | --- |
| Refresh data | Discover changes and review at least 14 days. Longer outages extend the window back to the last valid reading. |
| Synchronize history | Fetch the configured range again in blocks of up to 200 days per meter, with two seconds between blocks. |

Both actions share a lock and a minimum five-minute cooldown. A provider rate limit can extend the wait.
The cache restores data after restarts. A missed scheduled update triggers a catch-up attempt.
There is no hourly polling. Supported meters fetch at most the latest available day before today for hourly data.

## Water tariffs

Open **Configure → Add or replace a tariff** to see saved rates.
The beta recognizes water supplies whose name contains “agua” and whose unit is m³ or equivalent.

| Field | What to enter |
| --- | --- |
| Water supply | The supply sharing one fixed charge, even if it has several meters. |
| Effective from | First applicable day. The tariff remains active until the next effective date. |
| Price per m³ including taxes (EUR) | Final price per cubic meter. A decimal point or comma is accepted. |
| Monthly fixed charge including taxes (EUR) | Sum of fixed fees per month. Divide a two-month fixed charge by two. Enter 0 for no fee. |

Both amounts accept values from 0 to 100,000. Add a new date for a price increase.
To correct a rate, reuse its supply and date. Dates before the first tariff remain unpriced.
To reconstruct earlier costs, add the relevant rates and synchronize history.

**Example.** For €1.20/m³ and €18 fixed every two months, enter 1.20 and 9.
In a 30-day month the daily fee is €0.30. Using 0.150 m³ adds €0.18 for a total of €0.48 that day.

The fixed fee is divided by the calendar days in each month and counted once per supply.
Variable costs use the rate on the reading date.
The forecast projects observed average usage over the planned period and adds monthly charges.
It needs common dates, a valid opening reading, subsequent readings and a uniform tariff for the period.
The provider supplies the billing dates. Manual cycles and tiered pricing are unavailable.
Invoice rounding and billing dates may produce different totals.

## Statistics and Energy dashboard

In beta 2, **Synchronize history** reports start and outcome in Activity (GMG) and integration logs (INFO level).
The verified row count includes existing data and can cover multiple series per day. Check error logs if verification fails.
To inspect stored values open Tools → Actions and run `recorder.get_statistics` for the series and date range with `state`, `sum` and `change`.

1. Enable Recorder and **Import external water and cost statistics**. Save and wait for synchronization.
2. Search for `gomez_group_metering:` under **Developer tools → Statistics**.
3. In **Energy → Water** settings select one usage series per meter.
4. If the panel allows selecting total cost, use the whole supply cost only once. Avoid adding another price calculation.

| Identifier following `gomez_group_metering:` | Scope | Unit |
| --- | --- | --- |
| `water_<id>` | Cumulative consumption per water meter | m³ |
| `variable_<id>` | Cumulative variable charge per supply | EUR |
| `fixed_<id>` | Cumulative fixed charge per supply | EUR |
| `cost_<id>` | Cumulative total charge per supply | EUR |

Avoid counting an external series, the live counter and an old scraper such as Multiscrape for the same meter.
For multiple meters the charge covers the entire supply. The period cost sensor resets with each billing cycle.

The daily date uses local midnight as a statistical reference. Actual measurement time is unavailable.
A missing reading remains unknown. Equal readings on consecutive days confirm zero usage.
After a gap the difference appears on the next recorded date and that day's usage sensor stays unknown.
A falling counter skips the jump. Synchronization recalculates sums from cached history.
External costs run through the last available reading. The billing period fixed fee accrues locally each day.

## Available entities

| Device | Sensors and indicators |
| --- | --- |
| Account | Last successful update, next scheduled update, meter count and last synchronization status. |
| Meter | Counter value, reading date, age in days, type, estimated flag, daily, monthly and yearly usage. |
| Meter | Billing reading and date, hourly availability and latest hourly usage where supported. |
| Supply | Period start, next planned reading and days remaining. |
| Water supply | Unit price, monthly fee, period usage, variable cost, accrued fixed charge, accrued total and next bill forecast. |

Monthly and annual totals cover retrieved dates only. Billing readings can have lower precision than daily readings.

## Troubleshooting and privacy

| Symptom | What to check |
| --- | --- |
| Password expired | Renew it in the portal and reauthenticate the same account in Home Assistant. |
| Stale values | Compare the last successful synchronization and the last reading date. Publication can lag behind. |
| HTTP 429 or busy button | Wait for the current download or provider cooldown. Avoid repeated attempts. |
| Missing supply | Review the supply filter, clear it to include all supplies and refresh. |
| Missing cost or forecast | Check tariff coverage from the period start, common dates and the opening reading on each meter. |
| Missing statistics | Check Recorder, the import option, units and history range. Synchronize history after expanding it. |

Credentials live in the config entry. Protect local storage and backups.
Removing the entry clears the integration cache and preserves Recorder statistics.
Diagnostics contain counts and status flags. Never post credentials, bills, addresses or raw API responses.

## Development and checks

[Contributing](CONTRIBUTING.md) · [GitHub Actions](https://github.com/fherreror/ha-gmg-lecturas-agua/actions) · [MIT license](LICENSE)

Use `develop` for testing and pull requests into `main`.
For branch protection we recommend blocking deletion and force pushes, requiring a pull request and allowing zero approvals for a sole maintainer.
These GitHub settings are optional for installation.

The test matrix runs Core 2026.12.2. Hassfest and HACS validate the integration.
Quality checks code, documentation and secrets. CodeQL scans code.
The `audit` job uses pip-audit on the entire Core environment and can fail on a Home Assistant dependency
even when all functional tests pass. Review individual job logs before merging.
