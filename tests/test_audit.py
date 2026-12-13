import sys
from types import ModuleType

import pytest

from scripts.audit import KNOWN, PINS, check, verify_runtime


def report():
    return {
        "dependencies": [
            {
                "name": name,
                "version": v,
                "vulns": [{"id": i} for i in KNOWN] if name == "orjson" else [],
            }
            for name, v in PINS.items()
        ]
    }


def test_known_runtime():
    assert check(report(), 1) == 0


def test_missing_redirect(monkeypatch):
    monkeypatch.setitem(sys.modules, "orjson", ModuleType("orjson"))
    with pytest.raises(RuntimeError, match="redirected"):
        verify_runtime()


@pytest.mark.parametrize(
    ("package", "identifier"), [("orjson", "NEW"), ("meteorjson", "PYSEC-2026-4403")]
)
def test_unrelated_findings(package, identifier):
    data = report()
    next(p for p in data["dependencies"] if p["name"] == package)["vulns"].append(
        {"id": identifier}
    )
    assert check(data, 1) == 1


def test_scan_failure():
    with pytest.raises(RuntimeError):
        check(report(), 2)
    with pytest.raises(RuntimeError):
        check({"dependencies": []}, 1)


def test_patch_requires_review():
    data = report()
    next(p for p in data["dependencies"] if p["name"] == "orjson")["vulns"][0][
        "fix_versions"
    ] = ["4"]
    assert check(data, 1) == 1
