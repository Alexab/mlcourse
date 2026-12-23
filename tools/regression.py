"""Repeatable local acceptance tiers. Only the links tier contacts publishers."""

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Use individual processes to isolate server profiles and prevent stale imports.
SHORT = [
    "pytest -q tests/test_learning.py::test_catalog tests/test_grading.py tests/test_choice_review.py tests/test_content_lint.py tests/test_sources.py "
    "tests/test_lesson_math.py::test_margin_scale tests/test_lesson_math.py::test_bandwidth_curves",
    "tools.ui_regressions",
    "tools.ui_sources",
    "tools.ui_votes",
]
BROWSER = [
    "ui_smoke --all",
    "ui_route --source",
    "ui_student_route",
    "ui_catalog",
    "ui_itineraries",
    "ui_controls",
    "ui_controls --browser firefox",
    "ui_feedback",
    "ui_feedback --browser firefox",
    "ui_flow",
    "ui_frames",
    "ui_forecasts",
    "ui_journal",
    "ui_navigation",
    "ui_prep",
    "ui_reader",
    "ui_revision",
    "ui_targets",
    "ui_exports",
    "ui_keyboard",
    "ui_content",
    "ui_content --browser firefox",
]
FULL = [
    "coverage run --branch --source mlcourse -m pytest -q --tb=short",
    "coverage json",
    "tools.edge_cases",
    "tools.sweep",
    "tools.check_examples",
    *SHORT[1:],
    *["tools." + task for task in BROWSER],
]
TIERS = {"quick": SHORT, "full": FULL, "links": ["tools.check_sources"]}


def check(tier):
    env = dict(os.environ, PYTHONUTF8="1", OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
    out = ROOT / "artifacts" / "regression" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    out.mkdir(parents=True)
    env["COVERAGE_FILE"] = str(out / ".coverage")
    records = []
    print("Logs", out, flush=True)
    for i, command in enumerate(TIERS[tier]):
        argv = [sys.executable, "-u", "-m", *command.split()]
        if command == "coverage json":
            argv += ["-o", str(out / "coverage.json")]
        log = out / f"{i + 1:02d}-{argv[3]}.log"
        start = time.monotonic()
        print(command, flush=True)
        with log.open("wb") as stream:
            result = subprocess.run(argv, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT)
        elapsed = round(time.monotonic() - start, 2)
        records.append(dict(command=command, status=result.returncode, seconds=elapsed, log=log.name))
        (out / "results.json").write_text(json.dumps(records, indent=2), encoding="utf8")
        print("FAIL" if result.returncode else "OK", elapsed, "seconds", log.name, flush=True)
    return int(any(r["status"] for r in records))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tier", choices=TIERS)
    raise SystemExit(check(parser.parse_args().tier))
