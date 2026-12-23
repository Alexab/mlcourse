"""Regression checks for lesson controls. Uses disposable profiles, never an installed course."""
import argparse
from pathlib import Path
import tempfile
import threading

from playwright.sync_api import expect, sync_playwright
from mlcourse.courseware import UNITS, ROUTES
from mlcourse.server import create_server


class Session:
    def __init__(self, page, url):
        self.p = page
        self.url = url
        self.loc = page.locator

    def go(self, path, key=None):
        self.p.goto(self.url + '#' + path)
        if key:
            self.lesson(key)

    def lesson(self, key):
        self.loc('.intro h1').filter(has_text=key).wait_for()
        self.loc('#source').wait_for(state='attached')
        self.p.evaluate('document.fonts.ready')

    def section(self, name):
        selected = self.loc('header nav a[aria-current]')
        expect(selected).to_have_count(1)
        expect(selected).to_have_attribute('href', '#' + name)
        expect(selected).to_have_attribute('aria-current', 'page')
        expect(self.loc('header nav a.active')).to_have_attribute('href', '#' + name)

    def navigation(self):
        p = self.p
        self.go('map')
        self.loc('#dagMap').wait_for()
        self.section('home')
        self.go('chapter/P')
        self.loc('a.item[href="#lesson/P.01"]').wait_for()
        self.section('labs')
        labs = [k for k, u in UNITS.items() if u['route'] == 'lab']
        assert len(labs) == 12
        for key in labs:
            self.go('labs')
            self.loc(f'a.item[href="#lesson/{key}"]').click()
            self.lesson(key)
            expect(self.loc('.crumbLink')).to_have_attribute('href', '#labs')
            expect(self.loc('.intro h1')).to_be_focused()
            expect(self.loc('.intro h1')).to_be_in_viewport(ratio=1)
            self.section('labs')
            self.loc('[data-tab=tasks]').press('Enter')
            expect(self.loc('#tasks')).to_be_visible()
            self.section('labs')
            self.go('demo/' + key, key)
            expect(self.loc('#leaveDemo')).to_be_visible()
            self.section('demo')
            self.go('lesson/' + key, key)
            self.loc('#leaveDemo').wait_for(state='detached')
            self.section('labs')
            p.reload()
            self.lesson(key)
            self.section('labs')
            expect(self.loc('.intro h1')).to_be_focused()
        for width, height in ((1366, 768), (390, 844)):
            p.set_viewport_size(dict(width=width, height=height))
            self.go('lesson/P.02', 'P.02')
            self.section('labs')
            p.reload()
            self.lesson('P.02')
            self.section('labs')
            expect(self.loc('.intro h1')).to_be_in_viewport(ratio=1)
            self.loc('#lessonNext').press('Enter')
            self.lesson('P.03')
            self.section('labs')
            self.loc('#lessonPrev').click()
            self.lesson('P.02')
            self.section('labs')
            p.go_back()
            self.lesson('P.03')
            self.section('labs')
            expect(self.loc('#lessonNext')).to_have_attribute('href', '#lesson/P.04')
            self.loc('#contents').click()
            self.loc('#findLesson').fill('P.03')
            expect(self.loc('#found a[href="#lesson/P.03"]')).to_have_count(1)
            p.keyboard.press('Escape')
            route = list(ROUTES).index('Реализация с нуля')
            self.go(f'lesson/P.02/{route}', 'P.02')
            self.loc('#contents').click()
            self.loc('#findLesson').fill('P.03')
            self.loc(f'#found a[href="#lesson/P.03/{route}"]').press('Enter')
            self.lesson('P.03')
            expect(self.loc('#lessonNext')).to_have_attribute('href', f'#lesson/P.06/{route}')
            self.loc('#contents').click()
            self.loc('#findLesson').fill('P.04')
            expect(self.loc('#found')).to_contain_text('Вне маршрута')
            self.loc('#found a[href="#lesson/P.04"]').click()
            self.lesson('P.04')
            expect(self.loc('#lessonReturn')).to_have_text('↩ Вернуться в маршрут')
            expect(self.loc('#lessonReturn')).to_have_attribute('href', f'#lesson/P.03/{route}')
            self.loc('#lessonReturn').click()
            self.lesson('P.03')
            expect(self.loc('#lessonNext')).to_have_attribute('href', f'#lesson/P.06/{route}')
            self.loc('#lessonNext').click()
            self.lesson('P.06')
            self.section('labs')
            p.go_back()
            self.lesson('P.03')
            expect(self.loc('#lessonNext')).to_have_attribute('href', f'#lesson/P.06/{route}')
            expect(self.loc('#topLesson strong')).to_have_text('Реализация с нуля')
            expect(self.loc('#topLesson span')).to_contain_text('2 из')
            if width == 390:
                expect(self.loc('.routeContext')).to_be_visible()
                expect(self.loc('.routeContext')).to_contain_text('Реализация с нуля · 2 из')
            self.loc('[data-tab=tasks]').click()
            self.loc('header nav a[href="#help"]').click()
            self.loc('#terms').wait_for()
            self.section('help')
            p.go_back()
            self.lesson('P.03')
            expect(self.loc('#tasks')).to_be_visible()
            self.section('labs')
        p.set_viewport_size(dict(width=1366, height=768))
        self.go('lesson/01.02', '01.02')
        self.loc('#contents').click()
        self.loc('#findLesson').fill('P.03')
        self.loc('#found a[href="#lesson/P.03"]').click()
        self.lesson('P.03')
        expect(self.loc('#lessonNext')).to_have_attribute('href', '#lesson/P.04')
        self.loc('.crumbLink').click()
        self.loc('main a.item[href="#lesson/P.03"]').wait_for()
        self.section('labs')

    def editor(self):
        p = self.p
        self.go('lesson/01.01', '01.01')
        self.loc('[data-tab=tasks]').click()
        area = self.loc('#source')
        original = area.input_value()
        area.evaluate("e=>e.style.height='132px'")
        area.evaluate("e=>{e.scrollIntoView({block:'center'}); e.scrollTop=e.scrollHeight}")
        self.check_line(8)
        p.keyboard.insert_text('test')
        assert area.input_value().splitlines()[7].startswith('test')
        p.keyboard.press('Control+z')
        expect(area).to_have_value(original)
        area.press('Escape')
        p.keyboard.press('Tab')
        expect(area).not_to_be_focused()
        # Dismissing a navigation confirmation must leave the edited draft intact.
        area.press('Control+End')
        p.keyboard.insert_text('# draft')
        self.loc('#lessonNext').click()
        self.loc('#dlgCancel').wait_for()
        p.keyboard.press('Escape')
        expect(self.loc('#dialog')).not_to_be_visible()
        expect(area).to_have_value(original + '# draft')
        self.loc('#lessonNext').click()
        self.loc('#dlgOk').click()
        self.lesson('01.02')
        self.go('demo/01.01', '01.01')
        self.loc('[data-tab=code]').click()
        for width in (1366, 1365, 1366, 1920, 980):
            p.set_viewport_size(dict(width=width, height=768))
            self.check_line(8)
            expect(self.loc('.py-stage .scrollHint')).to_have_count(0)
            assert area.evaluate('e=>e.readOnly')
        p.set_viewport_size(dict(width=1366, height=768))
        for zoom in ('125%', '150%'):
            p.evaluate('value=>document.body.style.zoom=value', zoom)
            self.check_line(8)
        p.evaluate("document.body.style.zoom=''")

    def check_line(self, n):
        p = self.p
        area = self.loc('#source')
        area.evaluate("e=>e.scrollIntoView({block:'center'})")
        p.evaluate("()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
        assert self.loc('.py-editor').evaluate("""w=>{
            const [a,b,g]=['textarea','pre','.py-gutter'].map(k=>w.querySelector(k))
            return [b,g].every(e=>Math.abs(a.getBoundingClientRect().top-e.getBoundingClientRect().top)<1
                && Math.abs(a.clientHeight-e.clientHeight)<=1 && Math.abs(a.scrollTop-e.scrollTop)<=1)
        }""")
        line = self.loc('.py-line').nth(n-1).bounding_box()
        gutter = self.loc('.py-ln').nth(n-1).bounding_box()
        assert abs(line['y'] - gutter['y']) < 1
        p.mouse.dblclick(line['x']+24, line['y']+line['height']/2)
        assert area.evaluate("""(e,n)=>e.value.slice(0,e.selectionStart).split('\\n').length===n
            &&e.value.slice(e.selectionStart,e.selectionEnd).trim()==='print'""", n)

    def predictions(self):
        for key, where, wrong, right in [('01.04', '.mini', 0, 1), ('01.07', '.mathExplore', 1, 0)]:
            self.go('lesson/' + key, key)
            box = self.loc(where + ' .miniPoe').first
            box.locator('summary').click()
            card = box.locator('.poeMain')
            choices = card.locator('[data-poe]')
            choices.nth(wrong).click()
            expect(card.locator('.poeFeedback.bad')).to_be_visible()
            first = card.locator('.poeFirst').inner_text()
            assert 'ошибка' in first
            card.locator('.poeRetry').press('Enter')
            expect(choices.first).to_be_focused()
            expect(card.locator('.bad')).to_have_count(0)
            choices.nth(right).press('Enter')
            expect(card.locator('.poeFeedback')).to_contain_text('Верно.')
            expect(card.locator('.poeFirst')).to_have_text(first)
            expect(card.locator('.bad')).to_have_count(0)
            if key == '01.04':
                expect(self.loc('.mini .expand')).to_have_count(0)
                box.locator('.poeFollowup [data-poe="2"]').click()
                expect(box.locator('.poeFollowup .poeFeedback')).to_contain_text('Верно.')
                self.go('help')
                self.loc('#terms').wait_for()
                self.p.go_back()
                self.lesson(key)
                expect(card.locator('.poeFirst')).to_have_text(first)
                expect(box.locator('.poeFollowup .poeFeedback')).to_be_visible()
            else:
                self.loc('.mini .expand').click()
                expect(self.loc('.mini.large svg')).to_be_visible()
                self.loc('.mini .expand').press('Escape')
                expect(self.loc('.mini.large')).to_have_count(0)
                expect(self.loc('.mini .expand')).to_be_focused()

    def demonstration(self):
        self.go('demo/01.01', '01.01')
        task = self.loc('#demoTask')
        condition = task.inner_text()
        self.loc('#conceal').click()
        for step in (0, 1, 2):
            if step:
                self.loc('#next').click()
            expect(self.loc('#computation tbody tr')).to_have_count(step+1)
            assert task.inner_text() == condition
            expect(self.loc('#metrics')).not_to_be_visible()
            expect(self.loc('#tablePanel')).to_be_visible()
            expect(self.loc('#computation tbody td').first).to_be_visible()
            expect(self.loc('#computation .demoValue').first).not_to_be_visible()
            if step == 0:
                self.loc('[data-key=a]').press('ArrowRight')
                self.loc('#reveal').click()
                expect(self.loc('#explanation')).to_be_visible()
                expect(self.loc('#metrics')).not_to_be_visible()
                self.loc('#zoom').click()
                expect(self.loc('main.full #conceal')).to_be_visible()
                self.p.keyboard.press('Escape')
                expect(self.loc('#zoom')).to_be_focused()
                expect(self.loc('#demoTask')).to_be_visible()
                if self.loc('#fullscreen').is_visible():
                    self.loc('#fullscreen').click()
                    expect(self.loc('body:fullscreen')).to_have_count(1)
                    self.loc('#fullscreen').click()
                    expect(self.loc('body:fullscreen')).to_have_count(0)
                    expect(self.loc('#metrics')).not_to_be_visible()
        self.loc('#conceal').click()
        expect(self.loc('#metrics')).to_be_visible()
        expect(self.loc('#computation .demoValue').first).to_be_visible()
        self.go('demo/02.02', '02.02')
        self.loc('#conceal').click()
        expect(self.loc('#computation tbody tr').first.locator('td').nth(1)).to_have_text('A')
        self.go('demo/P.01', 'P.01')
        expect(self.loc('#conceal')).to_have_count(0)

    def plots(self):
        p = self.p
        self.go('lesson/01.01', '01.01')
        for step in (1, 2):
            self.loc('#next').click()
            expect(self.loc('#computation tbody tr')).to_have_count(step+1)
        dot = self.loc('#graphic .dot').first
        dot.evaluate("d=>d.scrollIntoView({block:'center'})")
        bb = dot.bounding_box()
        p.mouse.move(bb['x'] + bb['width']/2 + 2, bb['y'] + bb['height']/2 + 1)
        tip = self.loc('.plot-tooltip').first
        expect(tip).to_contain_text('Точка · x = 63, y = 129')
        expect(tip).to_contain_text('108,6')
        assert tip.locator('strong').first.evaluate("s=>getComputedStyle(s).color==='rgb(255, 255, 255)'")
        plot = self.loc('#graphic .plot').first.bounding_box()
        p.mouse.move(plot['x'] + .9 * plot['width'], plot['y'] + plot['height'] / 2)
        expect(tip).to_contain_text('Курсор')
        for key in ('02.01', '06.01'):
            self.go('lesson/' + key, key)
            slider = self.loc('.mini input').first
            svg = self.loc('.mini .picture svg').first
            self.loc('.mini .picture').first.evaluate("""e=>e.addEventListener(
                'pointerdown', event=>e.testPointerId=event.pointerId)""")
            svg.evaluate("e=>e.scrollIntoView({block:'center'})")
            bb = svg.bounding_box()
            before = slider.input_value()

            def move(x, y):
                p.mouse.move(bb['x'] + x*bb['width'], bb['y'] + y*bb['height'], steps=8)

            move(.05, .06)
            p.mouse.down()
            move(.96, .96)
            p.mouse.up()
            assert slider.input_value() != before
            assert not p.evaluate('getSelection().toString()')
            for event in ('leave', 'cancel'):
                move(.45, .4)
                p.mouse.down()
                if event == 'leave':
                    move(1.05, .8)
                else:
                    self.loc('.mini .picture').first.evaluate("""e=>e.dispatchEvent(
                        new PointerEvent('pointercancel',{pointerId:e.testPointerId,bubbles:true}))""")
                expect(self.loc('.mini .dragging')).to_have_count(0)
                p.mouse.up()
            slider.press('Home')
            initial = slider.input_value()
            slider.press('ArrowRight')
            assert slider.input_value() != initial
            self.loc('.mini h3').first.dblclick(position={'x': 24, 'y': 12})
            assert p.evaluate('getSelection().toString().trim()')

    def dialogs(self):
        self.go('lesson/01.04', '01.04')
        opener = self.loc('#contents')
        for method in ('escape', 'close'):
            opener.press('Enter')
            expect(self.loc('#findLesson')).to_be_focused()
            if method == 'escape':
                self.p.keyboard.press('Escape')
            else:
                self.loc('#closeDialog').click()
            expect(opener).to_be_focused()
        self.go('help')
        expect(self.loc('a[href="/katex/LICENSE"]')).to_contain_text('лицензия библиотеки')
        response = self.p.request.get(self.url + 'katex/LICENSE')
        assert response.ok and 'Khan Academy' in response.text()


def check(engine):
    with tempfile.TemporaryDirectory() as home, sync_playwright() as pw:
        server = create_server(Path(home))
        server.service.store.profile(name='Проверка управления')
        server.service.journal.configure('full')
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = getattr(pw, engine).launch()
        try:
            page = browser.new_page(viewport=dict(width=1366, height=768))
            errors = []
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.set_default_timeout(12000)
            page.set_default_navigation_timeout(60000)
            session = Session(page, f'http://127.0.0.1:{server.server_port}/')
            for test in (session.navigation, session.predictions, session.demonstration,
                         session.plots, session.dialogs, session.editor):
                print(engine, browser.version, test.__name__, flush=True)
                test()
                assert not errors, errors[:4]
            print('OK', engine)
        finally:
            browser.close()
            server.shutdown()
            server.server_close()
            server.service.jobs.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--browser', choices=['chromium', 'firefox'], default='chromium')
    check(parser.parse_args().browser)
