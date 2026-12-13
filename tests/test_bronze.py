"""Regression checks for the Marketplace Bronze self-assessment."""

import json
from pathlib import Path

import yaml

COMPONENT = Path("custom_components/gomez_group_metering")


def test_bronze_checklist():
    rules = yaml.safe_load(Path("quality_scale.yaml").read_text())["rules"]
    assert set(rules) == set(
        """
    action-setup appropriate-polling brands common-modules config-flow
    config-flow-test-coverage dependency-transparency docs-actions docs-conditions
    docs-high-level-description docs-installation-instructions docs-removal-instructions
    docs-triggers entity-event-setup entity-unique-id has-entity-name runtime-data
    test-before-configure test-before-setup unique-config-entry
    action-exceptions config-entry-unloading docs-configuration-parameters
    docs-installation-parameters entity-unavailable integration-owner log-when-unavailable
    parallel-updates reauthentication-flow test-coverage
    devices diagnostics discovery discovery-update-info docs-data-update docs-examples
    docs-known-limitations docs-supported-devices docs-supported-functions
    docs-troubleshooting docs-use-cases dynamic-devices entity-category entity-device-class
    entity-disabled-by-default entity-translations exception-translations icon-translations
    reconfiguration-flow repair-issues stale-devices
    async-dependency inject-websession strict-typing
    """.split()
    )
    for name, value in rules.items():
        if isinstance(value, dict):
            assert value["status"] == "exempt" and value["comment"].strip()
        elif name == "brands":
            assert value in ("done", "todo")
        else:
            assert value == "done"
    assert not json.loads((COMPONENT / "manifest.json").read_text())["requirements"]
    for image in ("icon.png", "logo.png"):
        assert (
            (COMPONENT / "brand" / image).read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
        )


def test_forms_explain_every_field():
    source = json.loads((COMPONENT / "strings.json").read_text())
    for language in ("es", "en"):
        translated = json.loads(
            (COMPONENT / "translations" / f"{language}.json").read_text()
        )
        for flow in ("config", "options"):
            for name, step in source[flow]["step"].items():
                for field in step.get("data", {}):
                    assert step["data_description"][field].strip()
                    assert translated[flow]["step"][name]["data_description"][
                        field
                    ].strip()
