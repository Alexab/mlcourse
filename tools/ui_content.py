"""Student DOM after glossary insertion, dataset round trips and keyboard access."""

import argparse

from mlcourse.courseware import UNITS
from tools.student import goto, opened, visit


def test_inline_nested_content(p):
    example = "**Значение $a^2$ и `a**2` в `#cases/robot2`** <img src=x>"
    result = p.evaluate(
        """async line=>{
        const {paper}=await import('/app.js')
        const doc=document.createElement('div')
        doc.innerHTML=paper([line,'- '+line,'','| Выражение |','| --- |','| '+line+' |'].join('\\n'))
        return ['p','li','td'].map(sel=>{
            const target=doc.querySelector(sel),bold=target.querySelector('strong')
            return [bold.querySelectorAll('.katex').length,bold.querySelector('code').textContent,
              bold.querySelector('a').hash,!!target.querySelector('img,.katex-error'),target.textContent.includes('<img src=x>')]
        })
    }""",
        example,
    )
    assert result == [[1, "a**2", "#cases/robot2", False, True]] * 3, result


def check(browser):
    pairs = []
    with visit(browser) as (p, origin, db, errors):
        test_inline_nested_content(p)
        p.set_default_timeout(30000)
        for k in UNITS:
            goto(p, origin, k)
            if k.endswith(".01"):
                print(browser, k, flush=True)
            for tab in ("tasks", "theory"):
                p.locator("[data-tab=" + tab + "]").first.evaluate("b=>b.click()")
                result = p.evaluate(
                    """tab=>{
                    const panel=document.getElementById(tab)
                    const box=panel.cloneNode(true)
                    box.querySelectorAll('pre,code,textarea,script,.katex,.editor,.console').forEach(el=>el.remove())
                    const match=box.textContent.match(/.{0,30}\\*\\*.{0,30}/)
                    return [panel.hidden,match?.[0],!!panel.querySelector('.katex-error'),
                      [...panel.querySelectorAll('strong')].some(s=>!s.textContent.trim() && !s.children.length && s.closest('#explanation'))]
                }""",
                    tab,
                )
                assert result == [False, None, False, False], (k, tab, result)
            for target in p.locator('main a[href^="#cases/"]').evaluate_all(
                "aa=>[...new Set(aa.map(a=>a.hash))]"
            ):
                p.locator(f'main a[href="{target}"]').first.evaluate("a=>a.click()")
                p.wait_for_selector("#dataset")
                assert p.input_value("#dataset") == target.split("/")[1], (
                    k,
                    target,
                    p.input_value("#dataset"),
                )
                p.go_back()
                opened(p, k)
                pairs.append((k, target))
            assert not errors, errors
        print(browser, len(UNITS), "lessons,", len(pairs), "dataset links", flush=True)
        assert not any(v == 3 for v in db.progress().values())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--browser", choices=["chromium", "firefox"], default="chromium")
    check(parser.parse_args().browser)
