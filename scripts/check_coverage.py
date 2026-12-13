"""Enforce Silver separately for statements and branches, using exact counts."""

import json
import sys
from pathlib import Path


def failures(report, component):
    for path in sorted(component.rglob("*.py")):
        record = report["files"].get(path.as_posix())
        if not record:
            yield f"{path}: missing coverage data"
            continue
        stats = record["summary"]
        for kind, covered, total in (
            ("lines", stats["covered_lines"], stats["num_statements"]),
            ("branches", stats["covered_branches"], stats["num_branches"]),
        ):
            if total and covered * 100 <= total * 95:
                yield f"{path}: {covered}/{total} {kind} (must exceed 95%)"


if __name__ == "__main__":
    data = json.loads(Path(sys.argv[1]).read_text())
    if not data["meta"]["branch_coverage"]:
        sys.exit("Branch coverage required")
    problems = list(failures(data, Path("custom_components/gomez_group_metering")))
    if problems:
        sys.exit("\n".join(problems))
