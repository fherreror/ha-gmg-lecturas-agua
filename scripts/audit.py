"""Apply the narrow Core 2026.12.2 exception to a complete pip-audit report."""

import json
import sys
from importlib import import_module
from importlib.metadata import version
from pathlib import Path

KNOWN = {"PYSEC-2026-4403", "PYSEC-2026-4404", "PYSEC-2026-4405", "PYSEC-2026-4406"}
PINS = {
    "homeassistant": "2026.12.2",
    "orjson": "3.13.0",
    "meteorjson": "3.13.0",
    "meteorjson-orjson": "0.1.0",
}


def verify_runtime():
    orjson = import_module("orjson")
    meteorjson = import_module("meteorjson")

    if any(version(name) != expected for name, expected in PINS.items()):
        raise RuntimeError("Core JSON package versions changed. Review SECURITY.md.")
    if not (
        orjson is meteorjson
        and orjson.__name__ == "meteorjson"
        and orjson.loads is meteorjson.loads
        and orjson.dumps is meteorjson.dumps
        and orjson.loads.__module__ == orjson.dumps.__module__ == "meteorjson"
    ):
        raise RuntimeError("orjson is not redirected to meteorjson")
    print("Verified orjson loads and dumps use meteorjson.")


def check(report, status):
    verify_runtime()
    packages = report["dependencies"]
    versions = {p["name"]: p.get("version") for p in packages}
    if not PINS.items() <= versions.items() or any(
        "skip_reason" in p for p in packages
    ):
        raise RuntimeError("Incomplete dependency report")
    findings = 0
    blocked = 0
    for package in packages:
        for vuln in package["vulns"]:
            findings += 1
            name = package["name"]
            identifier = vuln["id"]
            allowed = (
                name == "orjson"
                and package["version"] == PINS["orjson"]
                and identifier in KNOWN
                and not vuln.get("fix_versions")
            )
            blocked += not allowed
            print(
                "MITIGATED" if allowed else "BLOCKED",
                name,
                package["version"],
                identifier,
            )
    if status != int(bool(findings)):
        raise RuntimeError("Unexpected pip-audit exit code")
    return int(bool(blocked))


if __name__ == "__main__":
    sys.exit(check(json.loads(Path(sys.argv[1]).read_text()), int(sys.argv[2])))
