"""Reach wide tables and mathematical detail by keyboard at narrow widths."""

from playwright.sync_api import expect

from tools.student import goto, visit

PAGES = "01.09 02.06 02.10 03.15 04.10 05.09 06.11 07.05 07.13 08.10 11.07 11.12".split()
MATH = "02.09 03.15 04.07 07.12 11.01".split()


def check(engine):
    with visit(engine) as (p, o, db, errors):
        opened = 0
        p.set_default_timeout(30000)
        for k in dict.fromkeys(PAGES + MATH):
            goto(p, o, k)
            p.wait_for_selector("#explanation")
            p.evaluate("""async()=>{
                 document.querySelectorAll('main details').forEach(e=>e.open=true)
                 await document.fonts.ready
            }""")
            for width in [320, 390, 683, 1366] if k in MATH else [320, 390]:
                # 683 CSS px is the layout viewport at 200% zoom on a 1366px screen.
                p.set_viewport_size(dict(width=width, height=384 if width == 683 else 768))
                p.evaluate(
                    "()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(true))))"
                )
                assert p.evaluate("document.documentElement.scrollWidth<=innerWidth+2"), (k, width)
                if k in MATH:
                    assert p.locator("#theory .mathbox").count()
                    clipped = p.evaluate("""()=>[...document.querySelectorAll('#theory .mathbox')].filter(el=>
                       el.scrollWidth>el.clientWidth+3 && el.clientWidth &&
                       (el.tabIndex<0||!['auto','scroll'].includes(getComputedStyle(el).overflowX))) .length""")
                    assert not clipped, (k, width)
                    if width == 683:
                        box = p.locator("#theory .mathbox:has(.katex):visible").first
                        assert box.evaluate("e=>e.tabIndex") == 0, (k, width)
                        box.press("Enter")
                        expect(p.locator("dialog[open] .katex").first).to_be_visible()
                        p.keyboard.press("Escape")
                        expect(p.locator("dialog[open]")).to_have_count(0)
                if width > 390:
                    continue
                for table in p.locator("#explanation .tablewrap:visible").all():
                    if not table.evaluate("el=>el.scrollWidth>el.clientWidth+3"):
                        continue
                    expect(table).to_have_attribute("tabindex", "0")
                    table.evaluate("e=>{e.scrollLeft=0;e.focus()}")
                    for _ in range(table.locator("button,a[href]").count()):
                        p.keyboard.press("Tab")
                        area = p.locator(":focus")
                        info = area.evaluate("""e=>{
                            const box=e.getBoundingClientRect()
                            return [!!e.closest('.tablewrap'),box.left,box.right,e.classList.contains('definition')]
                        }""")
                        assert info[0] and info[1] >= -1 and info[2] <= width + 1, (engine, k, width, info)
                        if info[3]:
                            p.keyboard.press("Enter")
                            expect(p.locator("dialog[open]")).to_have_count(1)
                            p.keyboard.press("Escape")
                            expect(p.locator("dialog[open]")).to_have_count(0)
                            opened += 1
        assert opened and not errors, (opened, errors)
        print(engine, opened, "keyboard definitions")


if __name__ == "__main__":
    for browser in ["chromium", "firefox"]:
        check(browser)
