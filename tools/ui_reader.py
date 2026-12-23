"""Check in-flow diagrams and return positions using a disposable student profile."""
from math import exp
import json
from pathlib import Path
from tools.figure_values import check_values
from tools.reading import visit
from mlcourse.courseware import READING


def check():
    count=states=0
    catalog=json.loads(Path('mlcourse/course/widgets.json').read_text('utf8'))['reading']
    with visit() as (p,go):
        errors=[]
        p.on('pageerror',lambda e:errors.append(str(e)))
        for k,r in READING.items():
            if 'figures' not in r:continue
            go(k)
            if k=='07.07':
                computed=p.evaluate('''async () => {
                    const {compileExpr}=await import('/reading.js')
                    return ['-x^2','(-x)^2','2^-2','2^3^2'].map(s=>compileExpr(s)(3))
                }''')
                assert computed==[-9,9,0.25,512]
                widget=p.locator('[data-figure="som_decay"]')
                curves=widget.locator('polyline').evaluate_all('''lines=>lines.map(l=>
                    [...l.points].map(point=>(160-point.y)/145))''')
                assert len(curves)==2
                for curve,sigma in zip(curves,[1.5,0.6]):
                    assert len(curve)>1
                    for i,y in enumerate(curve):
                        x=4*i/(len(curve)-1)
                        assert abs(y-exp(-x*x/(2*sigma*sigma)))<1e-6,(i,y)
            assert p.locator('#insertLab .lab').count()==1
            assert p.locator('#localContents button').count()>=3
            p.click('#localContents summary')
            p.locator('#localContents button').first.click()
            assert not p.locator('#localContents').evaluate('el=>el.open')
            for name in r['figures']:
                widget=p.locator(f'[data-figure="{name}"]')
                assert widget.is_visible(),(k,name)
                expandable = widget.locator('.picture svg').count() > 0
                assert widget.locator('.expand').count() == int(expandable), (k, name)
                if expandable:
                    widget.locator('.expand').click()
                    assert widget.evaluate("e=>e.classList.contains('large')")
                states+=check_values(widget,name,catalog[name])
                initial=widget.locator('.picture').inner_html()
                widget.locator('input').press('ArrowRight')
                widget.locator('input').press('ArrowLeft')
                assert widget.locator('.picture').inner_html()==initial,(k,name)
                for key in ('End','Home'):
                    widget.locator('input').press(key)
                    html=widget.locator('.picture').inner_html()
                    assert html and all(w not in html for w in ('NaN','undefined','Infinity')),(k,name)
                if expandable:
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
            p.evaluate("document.querySelector('.lab').scrollIntoView({block:'start'})")
            y=p.evaluate('scrollY')
            p.click('#zoom')
            assert p.locator('main.full .lab').is_visible()
            p.click('#zoom')
            assert abs(p.evaluate('scrollY')-y)<4,k
            if k=='11.10':
                def switch(name):
                    b=p.locator(f'[data-tab={name}]').bounding_box()
                    p.mouse.click(b['x']+b['width']/2,b['y']+b['height']/2)
                switch('tasks')
                p.wait_for_selector('#tasks .task')
                switch('theory')
                assert abs(p.evaluate('scrollY')-y)<4
                assert p.locator('#theory .sources a').count()>=1
        assert not errors,errors[:5]
    print(states,"states",count,'in-text illustrations, endpoints, zoom and table of contents OK')


if __name__=='__main__':check()
