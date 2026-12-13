# Security

Use GitHub private vulnerability reporting if enabled or contact the maintainer privately.
Never submit credentials, tokens, invoices, serial numbers or raw responses.
Credentials live in the Home Assistant config entry. Protect local storage and backups.
TLS verification is enabled. Redirects are rejected. Only login and refresh use POST.
Diagnostics include counts and status flags only. The optional smoke test runs locally.

## Core 2026.12.2 and JSON compatibility

Use Home Assistant Core 2026.12.2 or newer. See the [official advisory](https://www.home-assistant.io/blog/2026/12/11/critical-security-update-in-home-assistant-2026-12-2/).
HACS enforces the minimum on supported installations. Check Core yourself for manual copies.

CI runs pip-audit in strict mode over the entire environment. The installed orjson distribution
remains visible to scanners. Before accepting any exception, [the audit check](scripts/audit.py)
imports orjson first in a fresh interpreter and verifies module identity and both loads and dumps.
The reviewed CI combination is Core 2026.12.2, orjson 3.13.0, meteorjson 3.13.0 and meteorjson-orjson 0.1.0.
Only these orjson findings can appear as MITIGATED while no fix version is reported.

- PYSEC-2026-4403
- PYSEC-2026-4404
- PYSEC-2026-4405
- PYSEC-2026-4406

A different finding, missing redirection, changed pin, available fix or incomplete scan fails the job.
Review and retire this exception when updating Core. Never add blanket package exclusions.
The check covers standard imports in CI. It cannot certify other installations or direct loading of native binaries.
The integration itself uses the standard Python json module.
