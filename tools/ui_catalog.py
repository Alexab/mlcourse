"""Check both tabs, the glossary and all listed prerequisites from a fresh profile."""

import json
from pathlib import Path

from mlcourse import choices, labs, problems, transfer
from mlcourse.courseware import READING, ROUTES, UNITS
from mlcourse.experiments import POE
from mlcourse.sources import READINGS
from tools.student import goto, opened, visit


def inventory():
    assert set(READINGS["lessons"]) == set(UNITS)
    assert set(problems.BANK) == {k for k, u in UNITS.items() if u["route"] == "core"}
    assert set(labs.LABS) == {k for k, u in UNITS.items() if u["route"] == "lab"}
    assert (set(choices.BANK) | set(transfer.KEYS) | set(POE)) <= set(UNITS)
    return {
        k: {
            "title": unit["title"],
            "route": unit["route"],
            "requires": unit["requires"],
            "itineraries": [title for title, route in ROUTES.items() if k in route.split()],
            "model": unit.get("interactive", True),
            "figures": READING[k].get("figures", []),
            "choices": len(choices.BANK.get(k, [])),
            "stages": len(problems.BANK[k][1]) if k in problems.BANK else 0,
            "code": k in problems.CODE,
            "transfer": k in transfer.KEYS,
            "prediction": k in POE,
            "source": READINGS["lessons"][k]["url"],
        }
        for k, unit in UNITS.items()
    }


def check():
    report = inventory()
    with visit() as (page, origin, db, errors):
        page.set_default_timeout(30000)
        for k, item in report.items():
            goto(page, origin, k)
            page.wait_for_selector("#explanation")
            expected = "Лабораторные" if item["route"] == "lab" else "Курс"
            assert page.inner_text("header nav [aria-current]") == expected, k
            for tab in ("tasks", "theory"):
                page.locator(f"[data-tab={tab}]").first.evaluate("button=>button.click()")
                page.evaluate("""async()=>{
                    document.querySelectorAll('main details').forEach(el=>el.open=true)
                    await document.fonts.ready
                }""")
                for width in (320, 390, 1366, 1920):
                    page.set_viewport_size(dict(width=width, height=768))
                    problem = page.evaluate("""()=>[
                        document.documentElement.scrollWidth-innerWidth,
                        document.querySelectorAll('main .katex-error').length,
                        [...document.querySelectorAll('main img')].filter(el=>el.complete&&!el.naturalWidth).length
                    ]""")
                    assert problem == [0, 0, 0], (k, tab, width, problem)
            page.set_viewport_size(dict(width=1366, height=768))
            definitions = page.evaluate("""()=>{
                return [...document.querySelectorAll('main .definition')].map(el=>{
                    el.click()
                    const dialog=document.querySelector('dialog[open]')
                    const ok=!!dialog?.querySelector('p')?.textContent.trim()&&!dialog.querySelector('.katex-error')
                    dialog?.close()
                    return [el.textContent,ok]
                })
            }""")
            assert all(ok for _, ok in definitions), (k, [title for title, ok in definitions if not ok])
            item["definitions"] = len(definitions)
            page.click("#contents")
            page.fill("#findLesson", k)
            assert page.locator(f'#found a[href="#lesson/{k}"]').count() == 1, k
            page.click("#closeDialog")
            for dep in item["requires"]:
                link = page.locator(f'main a[href="#lesson/{dep}"]').last
                link.evaluate("a=>a.click()")
                opened(page, dep)
                assert page.url == origin + "#lesson/" + dep
                assert page.get_attribute("#lessonReturn", "href") == "#lesson/" + k, (k, dep)
                page.go_back()
                opened(page, k)
            assert not errors, (k, errors)
            if k.endswith(".01"):
                print(k, flush=True)
        assert not any(v == 3 for v in db.progress().values())
    path = Path("artifacts/catalog-check.json")
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8")
    print(
        len(report),
        "lessons,",
        sum(x["definitions"] for x in report.values()),
        "definitions,",
        sum(len(x["requires"]) for x in report.values()),
        "prerequisites",
    )


if __name__ == "__main__":
    check()
