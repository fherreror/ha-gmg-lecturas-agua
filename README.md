# Gómez Group Metering for Home Assistant

![Water meter](custom_components/gomez_group_metering/brand/icon.png)

[Guía completa en español](README.es.md) · [Changes](CHANGELOG.md) · [Security](SECURITY.md) · [Testing](CONTRIBUTING.md)

0.1.0-beta.8 · Home Assistant Core 2026.12.2 or later · UI setup

The minimum includes the [Core security update](SECURITY.md#core-2026122-and-json-compatibility). Check your version before installing manually.

Unofficial read-only integration for the [owner portal](https://abonados.gomezgroupmetering.com).
Discover supplies across properties, retrieve remote readings and estimate water charges.
The integration never submits readings or changes provider records. The undocumented portal API can change.

[Installation](#installation) · [Devices](#which-device-to-open) · [Tariffs](#water-tariffs) · [Energy](#statistics-and-energy-dashboard) · [ApexCharts](#apexcharts-card) · [Troubleshooting](#troubleshooting-and-privacy)

## What you need

| Goal | Requirements |
| --- | --- |
| View readings and usage | Home Assistant, Internet access and an **owner** account with readings in the portal. HACS / Marketplace handles installation and updates. |
| Estimate the next bill | Add a tariff in **Gómez Group Metering** using charges from your bill. The provider supplies the billing dates. |
| View history in Energy | Use [Recorder](https://www.home-assistant.io/integrations/recorder/) and [Energy](https://www.home-assistant.io/docs/energy/water/), included in the default Home Assistant configuration. Enable imports in GMG. |

No Multiscrape, REST sensors, helpers, Utility Meter or Canal de Isabel II account required.
Imports use the owner portal. History from other systems remains separate.

**Field testing.** Beta 1 was tested with a real account for Marketplace installation, sign-in, daily cold water readings,
annual usage and costs in Energy. Heating, other supplies and hourly readings still need field validation.

## Installation

1. In HACS / Marketplace open the custom repositories menu.
2. Add `https://github.com/fherreror/ha-gmg-lecturas-agua` as an **Integration**.
3. Select version `0.1.0-beta.8`, download it and restart Home Assistant.
4. Go to **Settings → Devices & services → Add integration** and search for **Gómez Group Metering**.

If the version is missing, look for prereleases in the repository download selector in Marketplace.
To upgrade from a previous beta, download the update and restart. Keep your existing entry, tariffs and Energy sources.
Custom device names take precedence over the new defaults.

For local development copy only `custom_components/gomez_group_metering` to
`/config/custom_components/gomez_group_metering` and restart. No YAML or helpers are required.

## First setup

Enter the **Username** and **Password** for the owner portal. Add one entry per account.
After validating the login, the wizard opens **Synchronization**. Initial discovery includes all properties, supplies and meters.
The first download may take longer than a routine update.

Start with the defaults and check the last reading date. Then choose the history range,
set up tariffs and enable external statistics if you plan to use the Energy dashboard.

### Which device to open

Three devices are expected for one property with a single cold water meter.

| Example device | Purpose | Where to start |
| --- | --- | --- |
| **GMG** | Manage downloads for the account. | Check when the portal last responded and find the manual buttons here. |
| **Cold water · Meter** | Inspect one physical meter. | Compare the cumulative reading and its date with daily readings on the portal. Daily usage may be several days old. |
| **Cold water · Billing** | Group meters under one supply and apply one fixed charge. | Compare the accrued period cost since the last billing date with the forecast for the next planned reading. |

A successful download today can contain older readings. The billing reading comes from the provider's closing date
and may be rounded. Use daily meter readings to track usage.
If multiple properties share a supply name, identify meters by reading before renaming devices with the pencil.
Give the meter and billing device distinct names, such as “Kitchen” and “Home water”. The tariff selector uses the supply name.

### Synchronization

To change preferences, open **Settings → Devices & services → Gómez Group Metering → Configure → Synchronization**.

| Field | Default | Effect |
| --- | --- | --- |
| Daily update | On | Daily check with optional retries. Initial setup and manual buttons still work when disabled. |
| Local update time | 05:30 | Uses the Home Assistant time zone. The provider controls publication times. |
| Maximum daily retries | 0 | 0 to 23. Zero disables retries. Retry if any selected active meter lacks yesterday’s reading. |
| Hours between retries | 6 | 1 to 23 hours, starting from the scheduled local time. Only slots before midnight are used. |
| Import external water and cost statistics | Off | Requires Recorder. Sensors work independently of the import. |
| Initial history in days | 365 | From 1 to 1,827 days including today. Actual history may be shorter. |
| Optional start date | Empty | Overrides the day count. Choose today or up to 1,826 days ago. If a date is saved, select **Clear the start date and use the day count** and save. |
| Supplies | All | Available in Options after discovery. An empty selection includes future supplies. Selecting specific supplies restricts downloads to that list. |


A 05:00 update with two retries six hours apart checks again at 11:00 and 17:00 if needed.
A noon update with one eight-hour retry checks again at 20:00.
If **Refresh data** fills the gaps, remaining retries are skipped. Zero is a valid reading.
Retries respect the cooldown and provider limits.

**Example.** To import from January 2025, set the start date to January 1, 2025.
To switch back to the last 90 days, enter 90, check the clear date box and save.
Daily updates retain their usual window in either case.

After expanding the range, save and press **Synchronize history**. Shortening it does not delete imported data.
This range applies to each meter’s first download and full history sync.
With statistics enabled, saving a tariff recalculates costs from cached readings.

### Buttons and recovery

| Account button | When to use it |
| --- | --- |
| Refresh data | Discover changes and review at least 14 days. Longer outages extend the window back to the last valid reading. |
| Synchronize history | Fetch the configured range again in blocks of up to 200 days per meter, with two seconds between blocks. |

Both actions share a lock and a minimum five-minute cooldown. A provider rate limit can extend the wait.
Startup checks the account with an eight-second timeout and reuses a valid session from setup.
Home Assistant retries temporary connection failures and asks for reauthentication if credentials expire.
Entities may be unavailable until validation succeeds. Recorder history is preserved.
After validation the integration restores cached data and starts any required downloads in the background. A missed scheduled update triggers a catch-up attempt.
There is no hourly polling. Supported meters fetch at most the latest available day before today for hourly data.

### When an update fails

After a failed refresh, meter and billing entities become **Unavailable**.
The account keeps the last successful update time and its buttons. The sync status turns off.
Once the cooldown expires, press **Refresh data** or wait for the next daily run if enabled.
The next successful refresh restores the sensors. Restarting with cached data preserves the failure flag.
If the portal responds but a value is missing, such as daily usage after a gap, that sensor shows **Unknown**.

To see connection loss and recovery messages, set the logger
`custom_components.gomez_group_metering.coordinator` to `info`. Each transition is logged once.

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
Saving an earlier tariff recalculates imported costs from local readings. Sync history only if readings are missing.
Check effective dates on your bills. Prices are entered manually and may change midyear.

### Edit or delete a tariff

Open **Configure** on the account. These options appear when rates are saved.

- **Edit a tariff** lets you select a supply and date from the list. Adjust the prefilled values. Changing the date moves the rate while preserving the other rates. You cannot move it to an occupied date.
- **Delete a tariff** shows the selected rate. Check the confirmation box and submit to delete. Leaving it unchecked keeps the rate.
- To split a tariff into two periods, first add the later date with the amounts that apply from then on. Then edit the earlier amounts to keep all dates priced.

Deleting a rate extends the previous rate until the next one. Moving the earliest date forward or deleting it
removes costs for newly unpriced days on import. Removing the only rate clears the supply's costs.
Water volume and other rates are preserved. If imports are disabled, Recorder updates when you enable them again.

**Example.** For €1.20/m³ and €18 fixed every two months, enter 1.20 and 9.
In a 30-day month the daily fee is €0.30. Using 0.150 m³ adds €0.18 for a total of €0.48 that day.

The fixed fee is divided by the calendar days in each month and counted once per supply.
Variable costs use the rate on the reading date.
The forecast projects observed average usage over the planned period and adds monthly charges.
It needs common dates, a valid opening reading, subsequent readings and a uniform tariff for the period.
The provider supplies the billing dates. Manual cycles and tiered pricing are unavailable.
Invoice rounding and billing dates may produce different totals.

## Statistics and Energy dashboard

### Step 1. Prepare statistics

1. If you customized Home Assistant, check that [Recorder](https://www.home-assistant.io/integrations/recorder/) and Energy are enabled. Check that the Home Assistant currency is EUR for euro costs.
2. Open **Gómez Group Metering → Configure → Synchronization**, choose a range, enable **Import external water and cost statistics** and save. To include costs, enter supply tariffs covering the dates you want to price.
3. If you expanded the range after initial setup, open **GMG** and press **Synchronize history** once. Check Activity or the integration log at INFO level for the result. Verified rows include existing data and can cover multiple series per day.
4. Search **Developer tools → Statistics** for `gomez_group_metering:`. External statistics can appear here even when there is no corresponding entity under **States**.

### Step 2. Select the right series

One meter with a tariff typically produces four series. **Use only the first two in Energy**.
The water suffix identifies a meter. All three cost series share a supply suffix which can differ from the meter suffix.

| Example ID | Recorded value | Use in Energy |
| --- | --- | --- |
| `gomez_group_metering:water_<id>` | Reading and cumulative usage in m³ | **Water consumption** |
| `gomez_group_metering:cost_<id>` | Fixed plus variable cost in EUR | **Total cost** |
| `gomez_group_metering:fixed_<id>` | Prorated fixed charge | Inspect breakdown |
| `gomez_group_metering:variable_<id>` | Usage priced at each date's rate | Inspect breakdown |

1. Open **Settings → Dashboards → Energy** and edit the dashboard configuration. Under **Water**, add a water source or edit the source you are replacing.
2. Search for `water_` and select the GMG statistic for the meter. Avoid adding the live counter, daily usage or an old Multiscrape sensor for the same meter.
3. For cost tracking, choose the option to use an entity tracking **total costs**. Search for `cost_` and select the supply's GMG statistic. Disable cost tracking if you only want volume.
4. Save and open **Energy**. Select a complete month with readings and compare the volume and cost with monthly statistics. The amount already includes your fixed charge and any taxes entered.

**Multiple meters.** Add each `water_` once. For two meters on one supply, assign the single `cost_` to one meter
and disable cost tracking on the other. The charge covers both. For independent supplies, assign each its own cost.
You can limit supply selection during initial import to identify the relevant series.

**Avoid duplicate charges.** The accrued period cost sensor starts over each billing cycle.
Use the continuous `cost_` series for year-to-year comparisons. Adding another price calculation would duplicate charges.

### Step 3. Verify a month in Recorder

Under **Developer tools → Actions**, open the YAML editor and run this query.
Replace both IDs with those from **Statistics** and choose a month you imported. Remove the cost line if you have no tariff yet.
This optional read-only query does not belong in `configuration.yaml`.

```yaml
action: recorder.get_statistics
data:
  start_time: "2025-01-01 00:00:00"
  end_time: "2025-02-01 00:00:00"
  period: month
  statistic_ids:
    - gomez_group_metering:water_aaaa1111
    - gomez_group_metering:cost_bbbb2222
  types: [state, sum, change]
```

Read `change` for the month's volume or charge. The `sum` field accumulates from the start of the series.
For water, `state` is the closing meter reading. For example, a reading rising from 100 to 104 m³ means 4 m³ used.
At €1.20/m³ plus €9 per month, the full month costs €13.80.
If Recorder has data but Energy is blank, check the selected month and both IDs.

### Dates and missing readings

The daily date uses local midnight as a statistical reference. Actual measurement time is unavailable.
A missing reading remains unknown. Equal readings on consecutive days confirm zero usage.
After a gap the difference appears on the next recorded date and that day's usage sensor stays unknown.
A falling counter skips the jump. Synchronization recalculates sums from cached history.
External costs run through the last available reading. The billing period fixed fee accrues locally each day.

## ApexCharts Card

Install [ApexCharts Card](https://github.com/RomRider/apexcharts-card#statistics-without-an-entity)
**2.4.0 or later** from Marketplace to chart imported usage. This optional card works independently of the Energy dashboard.

1. Enable GMG statistics imports and check that Recorder has data for the desired period.
2. In **Developer tools → Statistics** search for `gomez_group_metering:water_` and copy the meter's full statistic ID.
3. Edit your dashboard, select **Add card → Manual** and paste one of the examples.
4. Replace `gomez_group_metering:water_aaaa1111` with the copied ID, keep the colon and save.

The `entity` field accepts an **external statistic ID** even if it is missing from the entity picker.
Enter it in YAML with the `statistics` block. The daily usage sensor only has its own history since Home Assistant began recording it.

### Daily usage over the last 30 days

```yaml
type: custom:apexcharts-card
header:
  show: true
  title: Water · Last 30 days
graph_span: 30d
span:
  end: day
series:
  - entity: gomez_group_metering:water_aaaa1111
    name: Usage
    type: column
    unit: m³
    float_precision: 3
    statistics:
      type: change
      period: day
      align: middle
```

Each column shows the volume used that day. `change` gives the difference over each period.
`state` would show the meter reading and `sum` the running total since the series began.
Avoid adding another sum with `group_by`. Pending days may be blank and usage during gaps may appear with the next reading.

### Monthly usage over the last 12 months

```yaml
type: custom:apexcharts-card
header:
  show: true
  title: Water · Last 12 months
graph_span: 1y
span:
  end: month
series:
  - entity: gomez_group_metering:water_aaaa1111
    name: Usage
    type: column
    unit: m³
    float_precision: 3
    statistics:
      type: change
      period: month
      align: middle
```

The current month includes only available readings. For monthly cost, duplicate this card,
copy the supply's full `gomez_group_metering:cost_…` ID, update the title and name, set `unit: EUR`
and `float_precision: 2`. The supply and meter suffixes can differ. Keep `type: change` under `statistics`.

**If you see “Entity not available”**, check the card version, refresh your browser after upgrading,
check the exact ID under Statistics and ensure `statistics` is nested inside the series.
If the chart is empty, check the date range with the Recorder query above.
The card reads Home Assistant. Refreshing the chart does not request readings from the provider.

## Available entities

| Device | Sensors and indicators |
| --- | --- |
| Account | Last successful update, next scheduled update, meter count and last synchronization status. |
| Meter | Counter value, reading date, age in days, type, estimated flag, daily, monthly and yearly usage. |
| Meter | Billing reading and date, hourly availability and latest hourly usage where supported. |
| Supply | Period start, next planned reading and days remaining. |
| Water supply | Unit price, monthly fee, period usage, variable cost, accrued fixed charge, accrued total and next bill forecast. |

Monthly and annual totals cover retrieved dates only. Billing readings can have lower precision than daily readings.

### Water display precision

GMG suggests three decimal places for water readings and usage in m³. For example, 0.001 m³ equals one litre.
Extra zeros on a rounded billing reading do not increase the precision of the provider’s data.
Manual precision settings take priority. To change one, open the entity settings and adjust display precision.
Amounts in euros keep two decimals. Updating does not require a history sync.

## Account and device management

To change your username or password, go to **Settings → Devices & services → Gómez Group Metering**.
Choose **Reconfigure** in the entry menu and enter the credentials for the same account.
A different account cancels the change. Use **Add hub** for a separate account.

Each refresh discovers meters in selected supplies. Leave the filter empty to include new supplies.
If the portal provides a meter serial number, GMG stores it locally and shows it on the device page. Hide it in screenshots.
The account and billing devices are services. Update times, meter count and status indicators appear under **Diagnostic**.
New installations disable **Reading type** and **Hourly readings supported** by default.
To enable them, open **Settings → Devices & services → Entities** and filter by integration and disabled status.

After a meter replacement, wait for a successful refresh or press **Refresh data**.
Confirm the new meter is present and review Energy sources before deleting the retired meter from its device page.
Manual removal requires a successful live inventory since the last reload. An outage, an empty inventory or filtering out
a supply still present in the portal prevents removal. GMG retains external statistics and makes no changes at the provider.

## Automation example

To detect a reading older than four days, create an empty automation, open **Edit in YAML**
and replace the example entity ID with your meter’s **Reading age** sensor.
This uses local data and updates the same notification each day the delay persists.

```yaml
alias: Check for overdue meter readings
triggers:
  - trigger: time
    at: "09:00:00"
conditions:
  - condition: numeric_state
    entity_id: sensor.my_meter_reading_age
    above: 4
actions:
  - action: persistent_notification.create
    data:
      notification_id: gmg_delay
      title: Water reading overdue
      message: Check the last successful sync and the meter reading date in GMG.
```

## Compatibility and limitations

- Daily cold water readings in m³ have been tested. Hot water, heating and hourly data depend on portal support and still need real-world validation.
- An owner account is required. Administrator accounts and meters absent from the portal are unsupported. GMG has no local radio or LAN connection.
- The portal may give only a date and publish readings late. After a gap, the difference between readings can span several days.
- Costs use a unit price and a monthly fee per effective date. Volume tiers and automatic tariff downloads are unsupported.

## Troubleshooting and privacy

| Symptom | What to check |
| --- | --- |
| Repairs warning | Enable Recorder and restart or turn off external statistics in Synchronization. |
| Password expired | Renew it in the portal and reauthenticate the same account in Home Assistant. |
| Stale values | Compare the last successful synchronization and the last reading date. Publication can lag behind. |
| HTTP 429 or busy button | Wait for the current download or provider cooldown. Avoid repeated attempts. |
| Missing supply | Review the supply filter, clear it to include all supplies and refresh. |
| Missing cost or forecast | Check tariff coverage from the period start, common dates and the opening reading on each meter. |
| Missing statistics | Check Recorder, the import option, units and history range. Synchronize history after expanding it. |

Credentials live in the config entry. Protect local storage and backups.
Removing the entry clears the integration cache and preserves Recorder statistics.
Diagnostics contain counts and status flags. Never post credentials, bills, addresses or raw API responses.

## Removal

1. To pause daily downloads while keeping the account, turn off **Daily update** in **Synchronization**.
2. To remove an account, open **Settings → Devices & services → Gómez Group Metering**. Use **Delete** in the entry menu and confirm. This removes its local credentials, tariffs and cache. The provider account stays intact.
3. Imported statistics remain in Recorder. Review Energy sources and dashboard cards if you want to stop displaying them. Removing a dashboard source preserves its history.
4. Once all accounts are removed, you can remove the downloaded repository in Marketplace and restart Home Assistant.

## Quality tracking

The [Bronze, Silver, Gold and Platinum self-assessment](quality_scale.yaml) follows the [Home Assistant rules](https://contributors.home-assistant.io/core/quality-scale/rules/).
Tests require more than 95% line and branch coverage per module and 100% coverage of the configuration flow.
The asynchronous client uses Home Assistant’s HTTP session. GitHub Actions runs `mypy --strict` on all 13 modules.
Registration in Core’s `.strict-typing` list requires inclusion in Core.
GMG is a custom Marketplace integration without an official tier. Brand artwork ships in the local `brand/` folder.
Publication in the Core brands repository is still pending.

## Development and checks

[Contributing](CONTRIBUTING.md) · [GitHub Actions](https://github.com/fherreror/ha-gmg-lecturas-agua/actions) · [MIT license](LICENSE)

Use `develop` for testing and pull requests into `main`.
For branch protection we recommend blocking deletion and force pushes, requiring a pull request and allowing zero approvals for a sole maintainer.
These GitHub settings are optional for installation.

The test matrix runs Core 2026.12.2. Hassfest and HACS validate the integration.
Quality checks code, documentation and secrets. CodeQL scans code.
The `audit` job uses pip-audit on the entire Core environment and can fail on a Home Assistant dependency
even when all functional tests pass. Review individual job logs before merging.
