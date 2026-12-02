"""Fail when any module of the integration has 95% test coverage or less.

The quality scale's test-coverage rule asks for more than 95% in every module, which pytest-cov's
``--cov-fail-under`` cannot check: it only looks at the total. Run the tests with
``--cov-report=json`` first; this reads the ``coverage.json`` it writes.

Usage:
    python scripts/check_coverage.py [coverage.json]

Exits 0 when every module is above the threshold, 1 otherwise.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

THRESHOLD = 95.0


def main(path: str = "coverage.json") -> int:
    files = json.loads(Path(path).read_text())["files"]
    if not files:
        print(f"{path} lists no files; run pytest with --cov first")
        return 1
    failing = {
        name: data["summary"]["percent_covered"]
        for name, data in sorted(files.items())
        if data["summary"]["percent_covered"] <= THRESHOLD
    }
    for name, data in sorted(files.items()):
        print(f"{data['summary']['percent_covered']:6.2f}%  {name}")
    if failing:
        print(
            f"\nAt or below {THRESHOLD:g}%: "
            + ", ".join(f"{name} ({percent:.2f}%)" for name, percent in failing.items())
        )
        return 1
    print(f"\nEvery module is above {THRESHOLD:g}%.")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
