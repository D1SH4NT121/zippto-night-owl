"""Single-command reproducible pipeline orchestrator for Zippto Night Owl.

Usage:
  python src/run_all.py                 # Full rebuild including dataset v1.1 download check
  python src/run_all.py --skip-download # Full rebuild using existing data/raw/
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

STEPS = [
    ("Download dataset v1.1", "src/download.py"),
    ("Phase 1: Clean raw data", "src/clean.py"),
    ("Phase 2: Unit economics", "src/metrics.py"),
    ("Phase 2b: Accounting scenarios & store-night fact", "src/accounting.py"),
    ("Phase 3: 12 DuckDB business questions", "src/run_questions.py"),
    ("Phase 4: Experiment readout & DiD", "src/experiment.py"),
    ("Phase 4b: Guardrails, MDE, city RCT & event study", "src/experiment_extras.py"),
    ("Phase 5 (Bonus 1): Customer cohorts & daytime habit", "src/customer_intelligence.py"),
    ("Phase 6 (Bonus 2): 4-week night demand forecast", "src/forecast.py"),
    ("Phase 6b: Stress-test & hub consolidation checks", "src/challenge_check.py"),
    ("Phase 8 (Bonus 3): AI analyst 44-question evaluation", "src/eval_ai_analyst.py"),
    ("Build compact data/app/ files", "src/build_app_data.py"),
    ("Build 10-page report/report.pdf", "src/build_report.py"),
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Rebuild the entire Zippto Night Owl pipeline.")
    parser.add_argument("--skip-download", action="store_true", help="Skip src/download.py")
    args = parser.parse_args()

    t_all = time.perf_counter()
    for label, rel in STEPS:
        if args.skip_download and rel == "src/download.py":
            print(f"[SKIP] {label}")
            continue
        print(f"\n=== {label} ({rel}) ===")
        t0 = time.perf_counter()
        res = subprocess.run([sys.executable, str(ROOT / rel)], cwd=str(ROOT))
        if res.returncode != 0:
            raise SystemExit(f"Step failed ({res.returncode}): {rel}")
        print(f"  Done in {time.perf_counter() - t0:.1f}s")
    print(f"\nALL PIPELINE STEPS COMPLETED in {time.perf_counter() - t_all:.1f}s.")


if __name__ == "__main__":
    main()
