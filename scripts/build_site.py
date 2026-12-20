#!/usr/bin/env python3
"""Assemble the static site from the page sources and the shared budget data."""

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
DOCS = ROOT / "docs"


def main() -> None:
    if SITE.exists():
        shutil.rmtree(SITE)
    SITE.mkdir()
    for name in ("index.html", "styles.css", "app.js", "engine.js", "favicon.svg"):
        shutil.copy(DOCS / name, SITE / name)
    data = SITE / "data"
    data.mkdir()
    for name in ("rules.json", "default_budget.json"):
        shutil.copy(ROOT / "budget" / "data" / name, data / name)
    shutil.copytree(ROOT / "samples", SITE / "samples")


if __name__ == "__main__":
    main()
