#!/usr/bin/env python3
"""Run all standalone Python verification checks for PVLDB-01 and PVLDB-02."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
SUITES = [
    ("01-projection-cut", "planner_and_blocks.py"),
    ("02-width-slack", "slack_verifiers.py"),
    ("02-width-slack", "weighted_check.py"),
    ("02-width-slack", "counting_interpolation_check.py"),
]


def main() -> int:
    for subdir, script in SUITES:
        cwd = ROOT / subdir
        print(f"==> Running {subdir}/{script} ...")
        res = subprocess.run([sys.executable, "-B", script], cwd=cwd)
        if res.returncode != 0:
            return res.returncode
    print("ALL STANDALONE VERIFICATION CHECKS PASSED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
