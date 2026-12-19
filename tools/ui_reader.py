"""Check in-flow diagrams and return positions using a disposable student profile."""
from tools.reading import visit
from mlcourse.courseware import READING


def check():
    count=0
    with visit() as (p,go):
        errors=[]
        p.on('pageerror',lambda e:errors.append(str(e)))
        for k,r in READING.items():
            if 'figures' not in r:continue
            go(k)
            assert p.locator('#insertLab .lab').count()==1
            assert p.locator('#localContents button').count()>=3
            p.click('#localContents summary')
            p.locator('#localContents button').first.click()
            assert not p.locator('#localContents').evaluate('el=>el.open')
            for name in r['figures']:
                widget=p.locator(f'[data-figure="{name}"]')
                assert widget.is_visible(),(k,name)
                widget.locator('.expand').click()
                assert widget.evaluate("e=>e.classList.contains('large')")
                for key in ('End','Home'):
                    widget.locator('input').press(key)
                    html=widget.locator('.picture').inner_html()
                    assert html and all(w not in html for w in ('NaN','undefined','Infinity')),(k,name)
                widget.locator('.expand').click()
                assert not widget.evaluate("e=>e.classList.contains('large')")
                count+=1
            if k=='03.02':
                # With a fixed scale, variance at n=4 must be a quarter of its value at n=1.
                p.locator('.mini input').press('ArrowRight')
                for _ in range(2): p.locator('.mini input').press('ArrowRight')
                assert p.locator('.gauge b').first.evaluate('el=>el.style.width')=='25%'
            if k=='11.10':
                for _ in range(5): p.locator('[data-figure=gru] input').press('ArrowRight')
                bars=p.locator('[data-figure=gru] .gauge .signed b').evaluate_all(
                    'els=>els.map(el=>[parseFloat(el.style.marginLeft),parseFloat(el.style.width)])')
                assert bars[0][0]==50 and bars[1][0]<50 and bars[2][1]==0,bars
            if k=='05.03':
                p.locator('[data-figure=entropy] input').press('End')
                assert p.input_value('[data-figure=partition] input')=='1'
            p.click('#toPlot')
            y=p.evaluate('scrollY')
            p.click('#zoom')
            assert p.locator('main.full .lab').is_visible()
            p.click('#zoom')
            assert abs(p.evaluate('scrollY')-y)<4,k
            if k=='11.10':
                p.click('#rail [data-quick=code]')
                p.wait_for_selector('#source')
                p.click('#contents')
                p.click('dialog [data-quick=theory]')
                assert abs(p.evaluate('scrollY')-y)<4
                p.click('#references')
                assert p.locator('dialog a[href*="lstm.html"]').count()==1
        assert not errors,errors[:5]
    print(count,'in-text illustrations, endpoints, zoom and table of contents OK')


if __name__=='__main__':check()
