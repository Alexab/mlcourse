"""End-to-end export checks on all student profiles in a disposable store."""

import json
import runpy
import tempfile
from pathlib import Path

from mlcourse.courseware import UNITS
from mlcourse.server import Service
from tools.lab_examples import valid_summary
from tools.student import visit

lab_examples = runpy.run_path("tests/test_learning.py")
bodies = lab_examples["BODIES"]
run = lab_examples["run"]


def check():
    with tempfile.TemporaryDirectory() as h:
        s = Service(Path(h))
        r = {}
        k = "P.02"
        a = s.api("open", dict(unit=k))["attempt"]
        args = dict(unit=k, aid=a["id"])
        txt = s.api("source", args)["text"].replace("return None", bodies[1]) + "\n# InitialPassedCode"
        runres = run(s, args, txt)
        r["pass"] = runres["passed"]
        for i in [1, 2]:
            r["phase" + str(i)] = s.api(
                "reflection",
                dict(
                    args,
                    note="При равенстве голосов надо выбрать меньшую метку среди наиболее частых классов.",
                    summary=valid_summary(k),
                ),
            )["phase"]
        old = s.api("source", args)
        s.api("save", dict(args, text=txt + "\n# NewDraft", hash=old["hash"]))
        for k in UNITS:
            if k != "P.02":
                a = s.store.attempt(k)
                s.store.update(a, note="Mark_" + k.replace(".", "_") + "_QA")
        rr = s.store.report(True)
        r["count"] = len(rr["attempts"])
        r["accepted"] = any(
            "InitialPassedCode" in v.get("code", "") and "NewDraft" not in v["code"] for v in rr["attempts"]
        )
        s.jobs.close()
        print(r, flush=True)
        for browser in ["chromium", "firefox"]:
            with visit(browser, h) as (p, o, db, errs):
                p.set_default_timeout(30000)

                def download(button):
                    with p.expect_download(timeout=30000) as ev:
                        p.click(button)
                    return ev.value.path().read_text("utf-8-sig")

                p.goto(o + "#history")
                p.wait_for_selector("#preview .panel")
                p.check("#also")
                p.check("#codeOpt")
                p.wait_for_function(
                    '()=>document.querySelector("#preview")?.innerText.includes("InitialPassedCode")'
                )
                p.wait_for_timeout(180)
                pr = p.inner_text("#preview")
                p.emulate_media(media="print")
                pp = p.inner_text("#preview")
                p.emulate_media(media="screen")
                j = json.loads(download("#json"))
                html = download("#html")
                az = {v["unit"]: v for v in j["attempts"]}
                m = {}
                for k in UNITS:
                    token = "Mark_" + k.replace(".", "_") + "_QA" if k != "P.02" else "InitialPassedCode"
                    m[k] = [
                        k in az,
                        az.get(k, {}).get("phase") == db.progress().get(k),
                        *[token in z for z in [pr, pp, html, str(az.get(k, {}))]],
                    ]
                r[browser] = dict(
                    entries=len(az),
                    log=m,
                    errors=errs,
                    draft=["NewDraft" in z for z in [pr, pp, html, str(az)]],
                    acceptedPhase=az["P.02"]["phase"],
                )
                print(
                    browser,
                    len(az),
                    [(k, v) for k, v in m.items() if not all(v)][:3],
                    r[browser]["draft"],
                    errs,
                    flush=True,
                )
                assert not errs and all(all(v) for v in m.values())
                assert not any(r[browser]["draft"]) and r[browser]["acceptedPhase"] == 3
                p.uncheck("#codeOpt")
                p.wait_for_function(
                    '()=>!document.querySelector("#preview").innerText.includes("InitialPassedCode")'
                )
                p.emulate_media(media="print")
                excluded_print = p.inner_text("#preview")
                p.emulate_media(media="screen")
                for text in [excluded_print, p.inner_text("#preview"), download("#json"), download("#html")]:
                    assert "InitialPassedCode" not in text and "NewDraft" not in text


if __name__ == "__main__":
    check()
