"""Verify every position, in-place prerequisite and return in both engines."""

from playwright.sync_api import expect

from mlcourse.courseware import ROUTES, UNITS
from tools.student import goto, opened, visit


def search(page, key):
    page.locator("#contents").press("Enter")
    page.fill("#findLesson", key)
    link = page.locator(f'#found a[href="#lesson/{key}"]')
    link.evaluate("a=>a.closest('details').open=true")
    link.press("Enter")
    opened(page, key)


def reload_visit(p):
    # Playwright's Firefox page.reload may issue a fresh navigation (a fifth
    # entry for a history of length four). Exercise the browser reload instead.
    before = p.evaluate("history.length")
    with p.expect_navigation():
        p.evaluate("location.reload()")
    assert p.evaluate("performance.getEntriesByType('navigation')[0].type") == "reload"
    assert p.evaluate("history.length") == before


def draft_roundtrip(p, o):
    goto(p, o, "P.02/5")
    p.click("[data-tab=tasks]")
    note = "Оставляю заметку перед переходом к теории."
    text = p.input_value("#source") + "\n# visit-specific draft\n"
    p.fill("#note", note)
    p.fill("#source", text)
    y = p.locator("#source").evaluate(
        """el=>{
        el.focus()
        el.scrollIntoView({block:'center',behavior:'instant'})
        el.setSelectionRange(4,10)
        return scrollY
    }"""
    )
    # Activate the link without moving focus out of the editor.
    p.locator('.labLinks a[href="#lesson/02.02"]').evaluate("a=>a.click()")
    p.click("#dlgOk")
    opened(p, "02.02")
    raw = p.evaluate("JSON.stringify(history.state)")
    assert note not in raw and "visit-specific" not in raw
    reload_visit(p)
    opened(p, "02.02")
    p.locator("#lessonReturn").press("Enter")
    opened(p, "P.02")
    expect(p.locator("#source")).to_have_value(text)
    expect(p.locator("#note")).to_have_value(note)
    p.wait_for_function(
        """y=>{const el=document.querySelector('#source')
        return document.activeElement===el && el.selectionStart===4 && el.selectionEnd===10
          && Math.abs(scrollY-y)<3}""",
        arg=y,
    )
    assert p.get_attribute("#lessonNext", "href") == "#lesson/P.03/5"


def check(browser):
    with visit(browser) as (p, o, db, errors):
        p.set_default_timeout(30000)
        n = m = 0
        for i, (title, sequence) in enumerate(ROUTES.items()):
            keys = sequence.split()
            p.set_viewport_size(dict(width=(1366, 390, 320)[i % 3], height=768))
            goto(p, o, keys[0] + "/" + str(i))
            print(browser, title, flush=True)
            for direction, indices in ((1, range(len(keys))), (-1, range(len(keys) - 1, 0, -1))):
                for j in indices:
                    k = keys[j]
                    opened(p, k)
                    url = f"#lesson/{k}/{i}"
                    assert p.url == o + url
                    assert not p.locator("#lessonReturn").count()
                    expect(p.locator(".routeContext")).to_contain_text(f"{j + 1} из {len(keys)}")
                    prev = p.locator("#lessonPrev")
                    if j:
                        assert prev.get_attribute("href") == f"#lesson/{keys[j - 1]}/{i}"
                    else:
                        assert not prev.count()
                    nxt = p.locator("#lessonNext")
                    target = f"#lesson/{keys[j + 1]}/{i}" if j + 1 < len(keys) else "#home"
                    assert nxt.get_attribute("href") == target, (k, target)
                    if direction == 1:
                        n += 1
                        missing = set(UNITS[k]["requires"]) - set(keys[:j])
                        if missing:
                            m += 1
                            for dep in missing:
                                link = p.locator(f'#theory .compact[open] a[href="#lesson/{dep}"]').first
                                assert link.is_visible(), (i, k, dep)
                                assert len(link.evaluate("a=>a.nextElementSibling.textContent")) > 25, (
                                    k,
                                    dep,
                                )
                                link.press("Enter")
                                opened(p, dep)
                                ret = p.locator("#lessonReturn")
                                assert ret.get_attribute("href") == url, (k, dep)
                                ret.press("Enter")
                                opened(p, k)
                        if j == 1:
                            search(p, "P.04")
                            search(p, "01.01")
                            reload_visit(p)
                            opened(p, "01.01")
                            expect(p.locator("#lessonReturn")).to_have_text("↩ Вернуться в маршрут")
                            assert p.get_attribute("#lessonReturn", "href") == url
                            p.go_back()
                            opened(p, "P.04")
                            p.locator("#lessonReturn").press("Enter")
                            opened(p, k)
                            assert p.url == o + url
                            expect(nxt).to_have_attribute("href", target)
                        if j == len(keys) - 1:
                            continue
                    (nxt if direction == 1 else prev).press("Enter")
            assert not errors, errors
            opened(p, keys[0])
            p.locator(".breadcrumb a").filter(has_text="Выйти из маршрута").press("Enter")
            p.wait_for_selector(".routeContext", state="detached")
            assert not p.locator("#lessonReturn").count()
        goto(p, o, "P.03/5")
        search(p, "P.04")
        expect(p.locator("#lessonReturn")).to_be_visible()
        p.evaluate(
            """()=>history.replaceState({...history.state,returnTo:{...history.state.returnTo,owner:'retired'}},'',location.href)"""
        )
        reload_visit(p)
        opened(p, "P.04")
        assert not p.locator("#lessonReturn").count()
        assert not errors, errors
        draft_roundtrip(p, o)
        assert not errors, errors
        print(browser, n, "positions,", m, "reminders and draft restore")


if __name__ == "__main__":
    for engine in ("chromium", "firefox"):
        check(engine)
