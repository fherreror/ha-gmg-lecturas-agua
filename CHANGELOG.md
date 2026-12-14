# Changelog

## 0.1.0-beta.8

- Add optional same-day retries for missing readings from yesterday, with configurable count and interval.
- Show the next applicable retry and skip remaining attempts after successful manual recovery.

## 0.1.0-beta.7

- Suggest three decimal places for water volumes in m³ while preserving manual display choices.
- Type the bundled client, coordinator, cache, entities, flows and statistics. Enforce strict mypy in CI.
- Test session reuse, display precision across reloads, missing identity and multi-rate billing.

## 0.1.0-beta.6

- Reconfigure credentials for the same account and allow manual removal of retired devices.
- Add service metadata, optional serial numbers, diagnostic categories, icons and translated exceptions.
- Warn in Repairs if statistics require an unavailable Recorder.
- Document Gold self-assessment, limitations and a local automation in both languages.

## 0.1.0-beta.5

- Mark meter and billing data unavailable after a failed sync while retaining account controls.
- Log connectivity transitions, preserve the failure flag across restarts and cancel sync jobs on unload.
- Serialize button actions and report cooldowns separately from operational errors.
- Document and test the ten Silver rules and enforce coverage for each module.

## 0.1.0-beta.4

- Validate the account before startup with a bounded wait, backoff and reauthentication.
- Reuse the validated client across setup and options, with typed entry runtime data.
- Explain form fields and removal in Spanish and English.
- Track Bronze rules locally and enforce full configuration flow line and branch coverage.

## 0.1.0-beta.3

- Edit saved prices, fees and dates. Confirm deletions and moves that shorten price coverage.
- Remove only unpriced cost statistics for the affected supply on import. Keep water history.

## 0.1.0-beta.2

- Document Energy setup, tariff changes and monthly Recorder checks in English and Spanish.
- Allow clearing a saved start date to resume day-based imports.
- Distinguish GMG, billing and meter devices. Respect user names in tariff selection.
- Report manual history sync progress and verify recorded states and sums after import.

## 0.1.0-beta.1

- Require Core 2026.12.2 and verify the meteorjson replacement during dependency audits.
- Initial owner portal client, discovery, daily readings and manual refresh.
- Optional Recorder water and cost statistics, EUR tariffs and estimates.
- Spanish and English setup flows and diagnostic summary.
