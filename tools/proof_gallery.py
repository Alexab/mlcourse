"""Build a local viewer for the 1:1 student-mode PNG fragments."""
import json
from pathlib import Path
import re
from PIL import Image

ROOT = Path("artifacts")


def read_capture(stage, lesson):
    directory = ROOT / ("proof-" + stage) / lesson
    index = directory / "index.json"
    if not index.exists():
        return {}
    groups = {}
    for tag, count in json.loads(index.read_bytes()).items():
        frames = groups[tag] = []
        for i in range(count):
            path = directory / f"{tag}{i}.png"
            with Image.open(path) as img:
                size = img.size
                img.verify()
            frames.append([path.relative_to(ROOT).as_posix(), *size])
    return groups


def build():
    source = Path("docs/PROOFREAD.ru.md").read_text(encoding="utf-8")
    lessons = []
    for key, title, note in re.findall(r"^\| \*\*([\dXP]+\.\d+)\*\* (.*?) \| (.*?) \| ",source,re.M):
        stages = {s:read_capture(s,key) for s in ("start","done","calculations","variations")}
        assert {"body","code","tasks"} <= stages["done"].keys(), key
        lessons.append(dict(id=key, title=title, note=note, **stages))
    assert lessons and len({l['id'] for l in lessons}) == len(lessons)
    data = json.dumps(lessons,ensure_ascii=False).replace("<",r"\u003c")
    dest = ROOT / "proofread.html"
    dest.write_text(HTML.replace("__LESSONS__",data),encoding="utf-8")
    print(len(lessons),dest)


HTML = """<!doctype html>
<html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>MLCourse · Вычитка курса</title>
<style>
*{box-sizing:border-box}body{margin:0;color:#142e38;background:#f2f5f4;font:16px/1.5 "Segoe UI",sans-serif}
header{background:#fff;border-bottom:1px solid #d5dfdd;position:sticky;top:0;z-index:1}
nav,main{max-width:1090px;margin:auto;padding:12px 20px}
nav,section{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
select,button{padding:7px 12px;border:1px solid #c1d3cf;border-radius:6px;color:#0f544c;background:white;font:inherit;cursor:pointer;max-width:100%}
select{flex:1;min-width:160px}button:hover,select:hover{background:#e2eeeb}
button:disabled{opacity:.45;cursor:default}button[aria-pressed=true]{color:white;background:#066b60}
section{width:100%;font-size:14px}small{color:#486461}
article{background:white;border:1px solid #d4dfdc;border-radius:9px;margin:18px auto 28px;overflow-x:auto}
img{display:block;max-width:none;height:auto;margin:auto}
h2{font-size:17px;font-weight:600;background:#e6eeed;padding:8px 18px;margin:0}
article a{display:block;width:max-content;margin:auto}
p{margin:6px 0 12px}output{font-size:14px;color:#375753}
@media(max-width:720px){header{position:static}nav,main{padding:9px}article{border-radius:0}}
</style>
<header><nav>
<strong>MLCourse · 1:1</strong><button id="prev" aria-label="Предыдущее занятие">←</button>
<select aria-label="Занятие"></select><button id="next" aria-label="Следующее занятие">→</button>
<output></output><section id="filters"></section>
</nav></header>
<main><p id="note"></p>
<small>Снимки при ширине окна 1366 пикселей. Для исходного размера установите масштаб браузера 100 %. Нажатие на снимок открывает PNG.
В длинных фрагментах строки на стыках повторяются. Отдельные запуски могут иметь разные исходные данные.</small>
<div id="pictures"></div></main>
<script>
const lessons=__LESSONS__, el=s=>document.querySelector(s), list=el('select')
let index=0,mode='body',before=false
lessons.forEach(l=>list.add(new Option(l.id+' · '+l.title,l.id)))
const tabs={body:'Чтение',plots:'Шаги модели',calculations:'Расчёт на шаге',variations:'Другие настройки',code:'Python',tasks:'Практика'}
function draw(){
 const l=lessons[index]
 list.selectedIndex=index
 el('output').textContent=(index+1)+' / '+lessons.length
 el('#note').textContent=l.note
 el('#prev').disabled=!index
 el('#next').disabled=index===lessons.length-1
 const filters=el('#filters'),container=el('#pictures')
 filters.replaceChildren()
 container.replaceChildren()
 function button(text,active,fn){
    const b=document.createElement('button')
    b.textContent=text
    b.setAttribute('aria-pressed',String(active))
    b.onclick=fn
    filters.append(b)
 }
 const blocks=before?l.start:l.done
 const byTab={body:[],plots:[],calculations:Object.entries(l.calculations),variations:Object.entries(l.variations),code:[],tasks:[]}
 for(const [tag,files] of Object.entries(blocks))byTab[tag in tabs?tag:'plots'].push([tag,files])
 if(!byTab[mode]?.length)mode=byTab.plots.length&&mode==='variations'?'plots':'body'
 if(l.start.body){
    button('До правок',before,()=>{before=true;draw()})
    button('После правок',!before,()=>{before=false;draw()})
 }
 for(const [key,name] of Object.entries(tabs)){
    if(!byTab[key].length||before&&['variations','calculations'].includes(key)) continue
    button(name,mode===key,()=>{mode=key;draw()})
 }
 if(before&&['calculations','variations'].includes(mode)){mode='body';return draw()}
 const groups=byTab[mode]
 let seq=0
 for(const [tag,files] of groups){
   const step=tag.match(/^(?:calc|s)([0-9]+)_$/)
   let label=step?'Шаг '+step[1]:tabs[mode]
   if(mode==='calculations')label+=' · отдельный запуск с раскрытым расчётом'
   if(mode==='variations')label+=' · '+(++seq)
   for(const [i,[url,w,h]] of files.entries()){
      const card=document.createElement('article'),title=document.createElement('h2'),a=document.createElement('a'),img=new Image()
      title.textContent=label+(files.length>1?' · фрагмент '+(i+1)+' из '+files.length:'')
      img.alt=l.id+' · '+title.textContent
      img.width=w
      img.height=h
      img.src=a.href=url
      a.target='_blank'
      a.rel='noopener'
      a.append(img)
      card.append(title,a)
      container.append(card)
   }
 }
 history.replaceState(null,'','#'+l.id+'/'+mode+(before?'/start':''))
 scrollTo(0,0)
}
function navigate(i){if(i>=0&&i<lessons.length){index=i;draw()}}
el('#prev').onclick=()=>navigate(index-1)
el('#next').onclick=()=>navigate(index+1)
list.onchange=()=>navigate(list.selectedIndex)
function openHash(){
 const [id,tab,stage]=location.hash.slice(1).split('/')
 before=stage==='start'&&!!lessons.find(l=>l.id===id)?.start.body
 mode=Object.hasOwn(tabs,tab)?tab:'body'
 navigate(Math.max(0,lessons.findIndex(l=>l.id===id)))
}
window.onhashchange=openHash
openHash()
</script></html>
"""

if __name__ == "__main__":
    build()
