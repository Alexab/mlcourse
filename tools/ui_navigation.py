"""Navigation, mathematical views and responsive layout with a disposable profile."""
from pathlib import Path
import tempfile
import threading
from playwright.sync_api import sync_playwright
from mlcourse.server import create_server


def check():
    out=Path('artifacts')
    out.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as home, sync_playwright() as pw:
        server=create_server(Path(home))
        server.service.store.profile(name='Проверка интерфейса')  # Skip the first-start form.
        server.service.journal.configure('full')
        threading.Thread(target=server.serve_forever,daemon=True).start()
        browser=pw.chromium.launch()
        p=browser.new_page(viewport={'width':1366,'height':768})
        p.set_default_timeout(20000)
        origin=f'http://127.0.0.1:{server.server_port}/'
        errors=[]
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.on('console',lambda m:errors.append(m.text[:180]) if m.type in ['error','warning'] else None)
        p.on('request',lambda r:errors.append(r.url[:100]) if not r.url.startswith((origin,'blob:','data:')) else None)

        def lesson(k):
            p.wait_for_function('k=>document.querySelector(".intro h1")?.textContent.startsWith(k)',arg=k)
            p.wait_for_selector('#formula .katex',state='attached')

        def go(k):
            p.goto(origin+'#lesson/'+k)
            lesson(k)

        def jump(button,k):
            p.click('#'+button)
            lesson(k)

        def layout(width,height):
            p.set_viewport_size(dict(width=width,height=height))
            p.evaluate('window.scrollTo(0,document.documentElement.scrollHeight)')
            p.wait_for_function('document.querySelector(".journey").getBoundingClientRect().top<=1')
            assert p.evaluate('document.documentElement.scrollWidth<=innerWidth'),(p.url,width)
            assert p.is_visible('#rail')==(width>=1220)
            for s in ('#contents','#lessonPrev','#lessonNext','[data-tab=theory]','[data-tab=tasks]'):
                a=p.locator(s).bounding_box()
                assert a and 0<=a['x'] and a['x']+a['width']<=width and 0<=a['y']<105,(s,a,width)
            # Playwright's click scrolls even a visible sticky button into view.
            # Click at the student's viewport coordinates to test actual restoration.
            def switch(name):
                rect=p.locator(f'[data-tab={name}]').bounding_box()
                p.mouse.click(rect['x']+rect['width']/2, rect['y']+rect['height']/2)
                assert p.is_visible('#'+name),(width,name)
            start=p.evaluate('scrollY')
            switch('tasks')
            assert p.locator('.intro').evaluate('e=>e.getBoundingClientRect().top>=document.querySelector(".journey").getBoundingClientRect().bottom-1'),width
            switch('theory')
            assert abs(p.evaluate('scrollY')-start)<3,width

        try:
            go('01.08')
            p.click('#contents')
            assert p.locator('#found .synopsis').first.inner_text().strip()
            p.click('#closeDialog')
            for pos,dest in [('7/024','07.05'),('05/51','05.07'),('09/47','02.09'),('09/54','04.08')]:
                p.click('#contents')
                p.fill('#findLesson',pos)
                assert p.locator('#found a').count()==1,pos
                if pos=='05/51':
                    assert 'скрытый' in p.inner_text('#found')
                suffix='/s09-54' if pos=='09/54' else ''
                p.click(f'#found a[href="#lesson/{dest}{suffix}"]')
                if suffix:assert '09/54' in p.inner_text('#slideTask')
                lesson(dest)
            p.click('#contents')
            p.fill('#findLesson','07/')
            assert p.locator('#found a').count()==77
            p.fill('#findLesson','Новикова')
            p.click('#found a[href="#lesson/03.07"]')
            lesson('03.07')
            assert p.locator('.derivation > h3').first.is_visible()
            p.locator('.mathExplore input').press('End')
            assert 'Противоречие' in p.inner_text('.mathExplore')
            jump('lessonNext','03.08')
            p.go_back()
            lesson('03.07')
            assert p.is_visible('.mathExplore') and p.input_value('.mathExplore input')=='24'
            go('02.10')
            jump('lessonNext','03.01')
            jump('lessonPrev','02.10')
            p.click('#rail a[href="#lesson/02.02"]')
            lesson('02.02')
            p.screenshot(path=out/'navigation.png')
            p.click('[data-tab=tasks]')
            p.fill('#answer1','0,375')
            p.evaluate('window.scrollTo(0,460)')
            y=p.evaluate('scrollY')
            button=p.locator('#contents').bounding_box()
            p.mouse.click(button['x']+16,button['y']+12)
            p.fill('#findLesson','X.02')
            p.click('#found a[href="#lesson/X.02"]')
            lesson('X.02')
            jump('lessonReturn','02.02')
            p.wait_for_function('y=>Math.abs(window.scrollY-y)<3',arg=y)
            assert p.is_visible('#answer1') and p.input_value('#answer1')=='0,375'
            p.click('#rail [href="#help"]')
            p.wait_for_selector('#terms')
            p.go_back()
            lesson('02.02')
            assert p.input_value('#answer1')=='0,375' and p.is_visible('#answer1')
            p.click('#topLesson')
            p.click('header a[href="#home"]')
            p.click('#routes')
            p.locator('dialog summary').first.click()
            p.click('dialog a[href="#lesson/02.02/0"]')
            lesson('02.02')
            jump('lessonNext','03.05')
            jump('lessonPrev','02.02')
            for size in [(1920,1080),(1366,768),(1280,720),(1024,650),(910,512),(671,620),(390,844),(360,700),(320,640)]:
                layout(*size)
            p.set_viewport_size(dict(width=390,height=844))
            p.locator('.lab').scroll_into_view_if_needed()
            p.screenshot(path=out/'navigation-phone.png')
            p.set_viewport_size(dict(width=1366,height=768))
            go('00.02')
            assert 'enumerate(rows, start=1)' in p.locator('#explanation').inner_text()
            assert '@@' not in p.locator('#explanation').inner_text()
            go('00.04')
            assert p.get_attribute('#lessonNext','href')=='#home'
            go('11.12')
            assert p.get_attribute('#lessonNext','href')=='#home'
            go('07.08')
            assert p.locator('#graphic .plot').count()==2
            go('X.13')
            p.click('#next')
            p.wait_for_selector('#computation tr.active')
            assert p.locator('.matrix').count()==2
            p.locator('.lab').scroll_into_view_if_needed()
            p.screenshot(path=out/'linkage.png')
            go('X.08')
            p.select_option('[data-key=mode]','2')
            p.wait_for_function("()=>document.querySelector('#explain').textContent.includes('смешиваем два прогноза')")
            assert 'P(B)' in p.inner_text('#computation')
            p.select_option('[data-key=mode]','1')
            p.wait_for_function("()=>document.querySelector('#explain').textContent.includes('Порог и ориентация')")
            go('X.10')
            if not p.is_visible('[data-key=xor]'):
                p.click('#moreKnobs summary')
            p.select_option('[data-key=xor]','1')
            p.wait_for_function("()=>document.querySelector('#metrics').textContent.includes('все равны')")
            assert 'Δ уровня' in p.inner_text('#computation')
            go('02.09')
            p.select_option('[data-key=mode]','4')
            p.wait_for_function("()=>document.querySelector('#explain').textContent.includes('LOO исключает')")
            assert 'Следующий вес' in p.inner_text('#computation')
            p.click('#next')
            p.wait_for_function("()=>document.querySelector('#step').value==='1'")
            go('08.06')
            assert p.input_value('[data-key=kind]')=='1'
            p.click('#next')
            p.wait_for_selector('#computation h3')
            p.select_option('[data-key=kind]','2')
            p.wait_for_function("()=>document.querySelector('#explain').textContent.includes('Следующий интервал')")
            go('03.07')
            assert p.locator('#graphic .plot').count()==2
            p.goto(origin+'#demo/07.05')
            lesson('07.05')
            assert not p.is_visible('#explanation')
            p.click('#reveal')
            assert p.locator('.derivation > h3').first.is_visible()
            assert p.is_visible('.mathExplore')
            p.click('#conceal')
            assert not p.is_visible('.reason')
            p.click('#contents')
            p.fill('#findLesson','08/32')
            p.click('#found a[href="#demo/08.08"]')
            lesson('08.08')
            jump('lessonNext','08.09')
            assert '#demo/08.09' in p.url and not p.is_visible('#rail')
            p.click('#contents')
            p.fill('#findLesson','08/36')
            p.click('#found a[href="#demo/08.07"]')
            lesson('08.07')
            jump('lessonNext','08.08')
            assert '#demo/08.08' in p.url and not p.is_visible('#rail')
            assert not errors,errors[:5]
            print('OK: 9 viewports, lesson boundaries, route, branch, draft, scroll, dictionary, slide search, demo, tree, missing values, LOO and figures')
        finally:
            browser.close()
            server.shutdown()
            server.server_close()
            server.service.jobs.close()


if __name__=='__main__':
    check()
