"""Create a local, offline before/after viewer from two captures of tools.reading."""
import json
from pathlib import Path
from mlcourse.courseware import UNITS, READING, SOURCES


BASE=Path('artifacts')
SPLIT={"01.05":2,
       "02.05":2,
       "03.02":3,
       "03.07":2,
       "03.08":2,
       "04.05":2,
       "05.02":2,
       "06.06":3,
       "07.10":2,
       "08.05":2,
       "11.04":2,
       "11.08":3,
       "11.09":2}
PREVIOUS={}
for key in UNITS:
    name=key.split('.')[0]
    if name in ('P','X'):
        PREVIOUS[key]=key
        continue
    for i in range(1,100):
        old=f'{name}.{i:02d}'
        if sum(SPLIT.get(f'{name}.{j:02d}',1) for j in range(1,i+1))>=int(key[3:]):
            PREVIOUS[key]=old
            break


def capture(version,k):
    folder=BASE/('reading-'+version)/k
    info=json.loads((folder/'check.json').read_text('utf8'))
    plots=sorted(folder.glob('plot*.jpg'),key=lambda f:f.stat().st_mtime,reverse=True)
    plots=sorted(plots[:len(info['frames'])])
    images=['first.jpg','theory.jpg']+[p.name for p in plots]+['code.jpg','tasks.jpg','notes.jpg']
    assert all((folder/f).is_file() for f in images)
    return dict(base=folder.relative_to(BASE).as_posix()+'/',pictures=images)


def generate():
    data=[]
    for k,u in UNITS.items():
        r=READING[k]
        data.append(dict(id=k,title=u['title'],old=PREVIOUS[k],guide=r.get('guide',''),outcome=r['result'],
                         source=SOURCES['teaching_'+r['ref']]['title'],
                         before=capture('dev5',PREVIOUS[k]),after=capture('dev6',k)))
    assert len(set(PREVIOUS.values()))==103
    html="""<!doctype html><html lang="ru"><meta charset="utf-8"><title>MLCourse · Сверка занятий dev6</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
body{font:16px/1.5 system-ui;color:#162f32;background:#f3f6f5;margin:0}
header{position:sticky;top:0;background:#154e48;padding:12px;display:flex;flex-wrap:wrap;gap:8px;align-items:center;color:white}
main{max-width:1460px;margin:auto;padding:16px}
button,select{font:inherit;padding:5px 9px;border-radius:6px;border:0;background:white;max-width:100%}
button{cursor:pointer}button:disabled{opacity:.5}#pair{display:flex;gap:10px}section{flex:1;min-width:0}
img{display:block;max-width:100%;margin:0 auto 12px;border-radius:6px}
h1{font-size:23px;margin:6px 0}h2{font-size:18px}small{color:#536968}
@media(max-width:850px){#pair{display:block}}
</style>
<header><button id="prev">←</button><select id="page" aria-label="Занятие"></select>
<button id="next">→</button><select id="panel" aria-label="Что сравнить"><option>Начало</option><option>Весь текст</option><option>Шаги модели</option><option>Python</option><option>Практика</option><option>Выводы</option></select>
<label><input type="checkbox" checked id="both"> Сравнить с dev5</label></header>
<main><h1></h1><p id="guide"></p><small></small><div id="pair"><section></section><section></section></div></main>
<script>
const data=DATA_JSON,q=s=>document.querySelector(s),page=q('#page'),panel=q('#panel')
data.forEach((v,i)=>page.add(new Option(v.id+' '+v.title,i)))
function show(){
 const index=page.selectedIndex,d=data[index],n=panel.selectedIndex
 q('h1').textContent=(index+1)+' / '+data.length+' · '+d.title
 q('#guide').textContent=d.guide+' '+d.outcome
 q('small').textContent='Методический ориентир · '+d.source+' · Нажмите на снимок для просмотра в натуральном размере.'
 q('#prev').disabled=!index
 q('#next').disabled=index===data.length-1
 document.querySelectorAll('section').forEach((el,i)=>{
  const o=i?d.after:d.before
  el.hidden=!i&&!q('#both').checked
  const files=n===2?o.pictures.slice(2,-3):[o.pictures.at(n<2?n:n-6)]
  el.replaceChildren()
  const h=document.createElement('h2')
  h.textContent=i?'dev6 · '+d.id:'dev5 · '+d.old
  el.append(h)
  files.forEach(f=>{
    const a=document.createElement('a'),img=new Image()
    img.alt=h.textContent+' · '+panel.selectedOptions[0].text
    a.href=img.src=o.base+f
    a.target='_blank'
    a.append(img)
    el.append(a)
  })
 })
 window.scrollTo(0,0)
}
q('#prev').onclick=()=>{page.selectedIndex--;show()}
q('#next').onclick=()=>{page.selectedIndex++;show()}
for(const el of [page,panel,q('#both')])el.onchange=show
show()
</script></html>"""
    path=BASE/'review-dev6.html'
    path.write_text(html.replace('DATA_JSON',json.dumps(data,ensure_ascii=False).replace('</','<\\/')),encoding='utf8')
    print(len(data),path)


if __name__=='__main__':generate()
