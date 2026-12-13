"""Presentation labels independent of registry and Recorder identities."""

from collections import defaultdict
from typing import Literal


def labels(
    names: dict[str, str], role: Literal["billing", "meter"], language: str
) -> dict[str, str]:
    spanish = language.split("-")[0] == "es"
    suffix = {
        "billing": "Facturación" if spanish else "Billing",
        "meter": "Contador" if spanish else "Meter",
    }[role]
    groups: defaultdict[str, list[str]] = defaultdict(list)
    for identifier, name in names.items():
        name = name.strip()
        if name.casefold() in {"agua fria", "agua fría"}:
            name = "Agua fría" if spanish else "Cold water"
        elif not spanish:
            name = {
                "agua caliente": "Hot water",
                "calefacción": "Heating",
                "calefaccion": "Heating",
            }.get(name.casefold(), name)
        groups[name].append(identifier)
    return {
        identifier: f"{name} · {suffix}" + (f" {i}" if len(ids) > 1 else "")
        for name, ids in groups.items()
        for i, identifier in enumerate(sorted(ids), 1)
    }
