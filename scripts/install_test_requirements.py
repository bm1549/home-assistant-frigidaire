"""Install the test requirements at the versions Home Assistant pins.

Home Assistant pins its indirect dependencies in ``package_constraints.txt``, which pip does not read
by itself. Without it, a new release of any of them can break the tests although nothing here changed
(#204). That file ships inside Home Assistant, so this installs the test plugin first, which brings
Home Assistant in, and then everything in ``requirements_test.txt`` under its constraints.

Usage:
    python scripts/install_test_requirements.py [--latest]

``--latest`` takes the newest test plugin, and so the newest Home Assistant, instead of the pinned one.
"""

import argparse
import importlib.util
import subprocess
import sys
from pathlib import Path

PLUGIN = "pytest-homeassistant-custom-component"
REQUIREMENTS = Path(__file__).resolve().parent.parent / "requirements_test.txt"


def _install(*args: str) -> None:
    """Install into the running interpreter's environment; uv's have no pip of their own."""
    if importlib.util.find_spec("pip"):
        command = [sys.executable, "-m", "pip", "install"]
    else:
        command = ["uv", "pip", "install", "--python", sys.executable]
    subprocess.run([*command, *args], check=True)


def _query(code: str) -> str:
    """Run code in a new interpreter, which sees what was just installed."""
    return subprocess.run([sys.executable, "-c", code], check=True, capture_output=True, text=True).stdout.strip()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--latest", action="store_true", help="Use the newest Home Assistant, not the pinned one.")
    args = parser.parse_args()

    lines = [line.strip() for line in REQUIREMENTS.read_text().splitlines()]
    requirements = [line for line in lines if line and not line.startswith("#")]
    plugin = next(line for line in requirements if line.startswith(f"{PLUGIN}=="))
    others = [line for line in requirements if line != plugin]

    if args.latest:
        _install("--upgrade", PLUGIN)
        plugin = f"{PLUGIN}=={_query(f'from importlib.metadata import version; print(version({PLUGIN!r}))')}"
    else:
        _install(plugin)

    package = _query("import homeassistant; print(homeassistant.__path__[0])")
    _install("-c", str(Path(package) / "package_constraints.txt"), plugin, *others)


if __name__ == "__main__":
    main()
