"""Run the displayed examples and a controlled change through the desktop job runner."""

import json
import math
import re
import runpy
import tempfile
import time
from pathlib import Path

from mlcourse import courseware as c
from mlcourse import labs, problems
from mlcourse.runs import Jobs
from tools.example_reference import verify

TESTS = Path(__file__).resolve().parents[1] / "tests"
REF = runpy.run_path(str(TESTS / "test_problem_oracle.py"))
BODIES = runpy.run_path(str(TESTS / "test_learning.py"))["BODIES"]
VALUES = json.loads((TESTS / "example_values.json").read_text("utf8"))


def expected(key, display, stage):
    story, stages = problems.BANK[key]
    params = REF["read_values"](story + " " + stages[stage][0], display["story"] + " " + display["question"])
    return float(REF["reference"](key, **params)[stage])


def run(jobs, key, code, check=""):
    r = jobs.start(key, 1, code, check)
    while r["status"] == "running":
        time.sleep(0.035)
        r = jobs.public(r["id"])
    assert r["status"] == "ok", (key, r["status"], r["output"][-800:])
    return r["output"].strip()


def examples():
    covered = set()
    for key in c.UNITS:
        at = c.lesson(key, 0)
        for tag, text in [
            ("w", (at["warmup"] or {}).get("code")),
            ("r", at["reading"].get("code")),
            ("e", c.code(key, 0)),
        ]:
            if (
                not text
                or tag == "e"
                and (key in labs.LABS or key in problems.CODE or text == at["reading"].get("code"))
            ):
                continue
            label = key + tag
            before, after, v0, v1 = VALUES[label]
            assert before in text and v0 != v1, label
            covered.add(label)
            yield label, text, v0
            yield label, text.replace(before, after, 1), v1
        if key in problems.BANK:
            for stage in [0, 2] if key in problems.CODE else [0]:
                orig = None
                for seed in range(60):
                    if seed and seed < 47:
                        continue
                    if stage:
                        prompt = problems.problem(key, seed, stage)[0]
                        src = c.code(key, seed).replace(
                            "result = None", "result = " + problems.BANK[key][1][stage][1]
                        )
                    else:
                        prompt = c.lesson(key, seed)["example"]
                        src = prompt["code"]
                    if src != orig:
                        yield key + str(stage), src, expected(key, prompt, stage)
                        if seed:
                            break
                        orig = src
                else:
                    raise AssertionError((key, stage, "No distinct variant"))
    assert covered == set(VALUES), set(VALUES) ^ covered


def same(actual, want):
    if isinstance(want, float):
        return math.isclose(float(actual), want, abs_tol=1e-7, rel_tol=1e-8)
    # Keep text and signs significant while tolerating BLAS rounding.
    pattern = r"([-+]?\d+(?:\.\d*)?(?:[eE][+-]?\d+)?)"
    left, right = (re.split(pattern, " ".join(x.split())) for x in (actual, want))
    return left[::2] == right[::2] and all(
        math.isclose(float(x), float(y), rel_tol=1e-6, abs_tol=1e-8) for x, y in zip(left[1::2], right[1::2])
    )


def check():
    verify(VALUES)
    rows = list(examples())
    with tempfile.TemporaryDirectory() as home:
        jobs = Jobs(home)
        try:
            # Small batches share interpreter startup, never the examples' globals.
            for i in range(0, len(rows), 16):
                batch = rows[i : i + 16]
                source = "import contextlib,io,json\n"
                for label, text, _ in batch:
                    source += f"""with contextlib.redirect_stdout(io.StringIO()) as buf:
    exec({text!r},{{'__name__':'__main__'}})
print(json.dumps(buf.getvalue().strip()))
"""
                lines = run(jobs, batch[0][0][:5], source).splitlines()
                assert len(lines) == len(batch), (i, lines)
                for line, (label, _, want) in zip(lines, batch):
                    assert same(json.loads(line), want), (label, line, want)
                print(i + len(lines), "examples checked", flush=True)
            for k in labs.LABS:
                for seed in (0, 47):
                    src = c.code(k, seed).replace("return None", BODIES[int(k[2:]) - 1])
                    run(jobs, k, src, labs.harness(k, seed))
            print(len(rows) // 2 + len(labs.LABS), "snippets with two inputs each")
        finally:
            jobs.close()


if __name__ == "__main__":
    check()
