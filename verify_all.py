#!/usr/bin/env python3
"""Run all standalone Python verification checks for PVLDB-01 and PVLDB-02."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
SUITES = [
    ("01-projection-cut", "planner_and_blocks.py"),
    ("02-width-slack", "slack_verifiers.py"),
    ("02-width-slack", "physical_check.py"),
    ("02-width-slack", "binary_check.py"),
    ("02-width-slack", "score_layouts.py"),
    ("02-width-slack", "weighted_check.py"),
    ("02-width-slack", "counting_interpolation_check.py"),
]


def main() -> int:
    if not __debug__:
        print("Verification requires assertions. Remove -O and PYTHONOPTIMIZE.", file=sys.stderr)
        return 2
    for subdir, script in SUITES:
        cwd = ROOT / subdir
        print(f"==> Running {subdir}/{script} ...", flush=True)
        res = subprocess.run([sys.executable, "-B", script], cwd=cwd)
        if res.returncode != 0:
            print(f"FAILED: {subdir}/{script} (exit {res.returncode})", file=sys.stderr)
            return res.returncode
    print("ALL STANDALONE VERIFICATION CHECKS PASSED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
