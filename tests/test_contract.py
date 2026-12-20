"""The browser engine has to produce the same report as the Python package."""

import json
import subprocess
from pathlib import Path

from budget.report import analyse_text

ROOT = Path(__file__).resolve().parents[1]


def test_javascript_matches_python_on_sample_statements():
    for name in ("sydney.csv", "westpac.csv"):
        text = (ROOT / "samples" / name).read_text(encoding="utf-8")
        python_report = analyse_text(text)
        completed = subprocess.run(
            ["node", "scripts/analyse.mjs", str(ROOT / "samples" / name)],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
        javascript_report = json.loads(completed.stdout)
        assert javascript_report == python_report
