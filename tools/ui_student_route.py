"""Walk the core using visible prompts, reviewed answers and genuine next links."""

import json
import runpy
import tempfile
from pathlib import Path

from mlcourse import problems
from mlcourse.courseware import UNITS
from tools.student import opened, visit

TESTS = Path(__file__).resolve().parents[1] / "tests"
ORACLE = runpy.run_path(str(TESTS / "test_problem_oracle.py"))
ANSWERS = json.loads((TESTS / "choice_answers.json").read_text("utf8"))


def solve(p, k, seed):
    tasks = p.locator("#exercises > .task:not(.choice)")
    assert tasks.count() == 3, k
    story, stages = problems.BANK[k]
    for j in range(3):
        task = tasks.nth(j)
        common = p.locator("#exercises > .taskStory")
        text = (
            (common if common.count() else task.locator(".taskStory")).inner_text()
            + " "
            + task.locator("p strong").inner_text()
        )
        visible = problems.problem(k, seed, j)[0]
        assert text == " ".join((visible["story"] + " " + visible["question"]).split()), (k, j, text)
        vals = ORACLE["read_values"](story + " " + stages[j][0], text)
        number = float(ORACLE["reference"](k, **vals)[j])
        if j == 2 and k in problems.CODE:
            src = p.input_value("#source")
            assert "result = None" in src, k
            p.fill("#source", src.replace("result = None", "result = " + stages[j][1]))
            p.click("#run")
            p.wait_for_function(
                '()=>document.querySelector("#console").textContent.includes("Готово")', timeout=65000
            )
        else:
            p.fill("#answer" + str(j), f"{number:.5f}".replace(".", ","))
    picks = p.evaluate(
        """async answers=>{
       const {inline}=await import('/app.js')
       return [...document.querySelectorAll('#exercises .choice')].map((el,i)=>{
          const temp=document.createElement('span')
          temp.innerHTML=inline(answers[i])
          const matches=[...el.querySelectorAll('label > span')].filter(s=>s.textContent===temp.textContent)
          if(matches.length!==1)throw Error('Missing or ambiguous option '+i+': '+temp.textContent)
          return matches[0].previousElementSibling.value
       })
    }""",
        ANSWERS.get(k, []),
    )
    assert len(picks) == len(ANSWERS.get(k, []))
    for j, v in enumerate(picks):
        p.check(f'input[name=choice{j}][value="{v}"]')
    p.click("#submit")
    p.wait_for_function('()=>document.querySelector("#phase").textContent.includes("Освоено")', timeout=12500)


def verify_next(p, k, target):
    actual = p.get_attribute("#lessonNext", "href")
    assert actual == target, (k, "next", actual, target)


def check():
    keys = [k for k, u in UNITS.items() if u["route"] == "core"]
    with tempfile.TemporaryDirectory() as h:
        with visit("chromium", h) as (p, o, db, errors):
            assert not db.progress()
            p.locator(".hero a").first.click()
            for n, k in enumerate(keys):
                print(k, flush=True)
                opened(p, k)
                target = "#lesson/" + keys[n + 1] if n + 1 < len(keys) else "#home"
                verify_next(p, k, target)
                p.locator("[data-tab=tasks]").first.click()
                solve(p, k, db.attempt(k)["seed"])
                assert db.progress().get(k) == 3, k
                assert not errors, errors
                p.click("#lessonNext")
            p.wait_for_selector(".hero")
            assert p.url == o + "#home"
        with visit("chromium", h) as (p, o, db, errors):
            assert all(db.progress().get(k) == 3 for k in keys)
            assert not errors, errors
            print("Restart OK", len(keys), "lessons", 3 * len(keys), "stages", len(problems.CODE), "programs")


if __name__ == "__main__":
    check()
