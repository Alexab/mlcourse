import {illustration,setupFigures} from './reading.js'
import {illustrate} from './derivations.js'
import {frame} from './steps.js'
import {esc,num,charts,table,color,surface} from './plots.js'
import {note,enter,apiCall,changeView,leave,flush} from './journal.js'
const $=q=>document.querySelector(q), all=q=>[...document.querySelectorAll(q)]
const root=$('#root'),dlg=$('#dialog')
let course,current,tab='theory',busy=false,play,saveTimer,sceneTimer,sceneAbort,toastTimer,serial=0
const views=new Map(),backlinks=new Map()
// The ravine runs along x: looking across it keeps the floor and the path in view.
const VIEW_ANGLE=64
let lastRead,restoreReading=false,navEpoch=0
history.scrollRestoration='manual'
const titles=['Изучается','Первый расчёт','Практика выполнена','Освоено']
const status=n=>n===-1?'Нужна повторная проверка':titles[n]||'Не начато'
const pct=(n,total)=>`<div class="progress"><div style="width:${100*n/total}%"></div></div>`
const formula=(s,block=true)=>{try{return katex.renderToString(s,{displayMode:block,throwOnError:true,trust:false})}catch(e){console.warn(e);note('katex',{msg:String(e.message).slice(0,300)});return esc(s)}}
const box=s=>`<div class="mathbox" tabindex="0" title="Прокрутите длинную формулу или нажмите для увеличения">${formula(s)}</div>`
const inline=s=>s.split(/\$([^$\n]+)\$/g).map((part,i)=>i%2?formula(part,false):esc(part).replace(/\*\*(.*?)\*\*/g,'<strong>$1</strong>')).join('')
function paper(s){
 const body=[],snippet=[],items=[],rows=[]
 function flush(){
   if(snippet.length)body.push('<pre class="script"><code>'+esc(snippet.splice(0).join('\n'))+'</code></pre>')
   if(items.length)body.push('<ul class="points">'+items.splice(0).map(i=>'<li>'+inline(i)+'</li>').join('')+'</ul>')
   if(rows.length){
     const cells=r=>r.replace(/^\||\|$/g,'').split('|').map(x=>x.trim())
     const [head,...rest]=rows.splice(0).filter(r=>!/^\|[\s:|-]+\|$/.test(r)).map(cells)
     body.push('<div class="tablewrap"><table class="plain"><thead><tr>'+head.map(h=>'<th>'+inline(h)+'</th>').join('')+'</tr></thead><tbody>'+
       rest.map(r=>'<tr>'+r.map(x=>'<td>'+inline(x)+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>')
   }
 }
 for(const l of s.split('\n')){
   if(l.startsWith('@@')){snippet.push(l.slice(2));continue}
   if(l.startsWith('- ')&&!rows.length){if(snippet.length)flush();items.push(l.slice(2));continue}
   if(l.startsWith('|')&&!items.length){if(snippet.length)flush();rows.push(l);continue}
   flush()
   if(l.startsWith('%% ')){
     const [name,caption='']=l.slice(3).split(' | ')
     body.push(`<figure class="sketch"><img src="fig/${encodeURIComponent(name.trim())}.svg" alt="${esc(caption)}"><figcaption>${inline(caption)}</figcaption></figure>`)
     continue
   }
   if(l)body.push(l.startsWith('$$')?box(l.slice(2).replace(/\$\$$/,'')):l.startsWith('### ')?'<h3>'+esc(l.slice(4))+'</h3>':'<p>'+inline(l)+'</p>')
 }
 flush()
 return body.join('')
}
function selfCheck(title,question,answer){
 return `<div class="selfcheck"><strong>${esc(title)}</strong><p>${inline(question)}</p>
 <details class="reason"><summary>Сверить свой ответ</summary><p>${inline(answer)}</p></details></div>`
}
function derivation(d){
 return `<section class="derivation"><h3>${esc(d.title)}</h3>
 ${paper(d.body)}
 ${selfCheck('Вопрос к разделу',d.question,d.answer)}</section>`
}
function toast(s){let t=$('#toast');t.textContent=s;t.hidden=false;clearTimeout(toastTimer);toastTimer=setTimeout(()=>t.hidden=true,5500)}
async function api(op,b={},opts={}){
 apiCall(op)
 let res,data
 try{
   res=await fetch('/api/'+op,{method:'POST',headers:{'Content-Type':'application/json','X-MLCourse':$('meta[name=session]').content},body:JSON.stringify(b),keepalive:op==='remember',signal:opts.signal})
   data=await res.json()
 }catch(e){
   if(e.name==='AbortError'){e.logged=true;throw e}
   note('api-error',{op,msg:'Нет связи с сервисом: '+e.message});e.logged=true;throw e
 }
 if(data.error||!res.ok){
   const e=Error(data.error||'Ошибка сервиса');e.logged=true
   note('api-error',{op,status:res.status,msg:e.message.slice(0,300)})
   throw e
 }
 return data
}
function call(op,body={},c=current,opts={}){return api(op,{unit:c.unit.id,aid:c.attempt.id,...body},opts)}
window.addEventListener('unhandledrejection',e=>{if(e.reason?.name==='AbortError')return;toast(e.reason.message);console.error(e.reason)})
function download(name,data,type='application/json'){
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([data],{type}));a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}
function modal(title,html){
 dlg.innerHTML=`<div class="row spread"><h2>${esc(title)}</h2><button id="closeDialog" aria-label="Закрыть">✕</button></div>${html}`
 $('#closeDialog').onclick=()=>dlg.close()
 if(!dlg.open)dlg.showModal()
 dlg.querySelectorAll('a[href^="#"]').forEach(a=>a.onclick=()=>dlg.close())
}
// Annotate only prose, never formula markup, code, existing links or form labels.
function inlineTerms(){
 const lookup=new Map(Object.keys(course.glossary).map(k=>[k.toLocaleLowerCase('ru'),k]))
 // A term opens its definition once per page; later occurrences stay plain text.
 const seen={theory:new Set(),tasks:new Set()}
 for(const block of all('#theory .lead,#explanation p,#tasks p')){
   const page=block.closest('[data-page]')?.id==='tasks'?seen.tasks:seen.theory
   const walker=document.createTreeWalker(block,NodeFilter.SHOW_TEXT)
   const nodes=[]
   while(walker.nextNode())if(!walker.currentNode.parentElement.closest('button,a,pre,code,.katex,strong'))nodes.push(walker.currentNode)
   for(const node of nodes){
     const parts=node.data.split(/([\p{L}\d]+(?:-[\p{L}\d]+)*)/gu)
     const linked=parts.map((word,i)=>{
       const key=i%2&&lookup.get(word.toLocaleLowerCase('ru'))
       if(!key||page.has(key))return word
       page.add(key)
       const el=document.createElement('button')
       el.type='button';el.className='definition';el.textContent=word
       el.title='Открыть определение · '+key
       el.onclick=()=>modal(key,'<p>'+inline(course.glossary[key])+'</p>')
       return el
     })
     if(linked.some(x=>typeof x!=='string'))node.replaceWith(...linked)
   }
 }
}
function unit(id){return course.units.find(u=>u.id===id)}
function line(u,where='lesson',target=null,annotate=false){
 let phase=course.progress[u.id]
 return `<a class="item ${current?.unit.id===u.id?'current':''}" href="${target||'#'+where+'/'+u.id}"><span class="num">${u.id}</span><span>${esc(u.title)}${annotate&&u.lead?`<span class="synopsis">${inline(u.lead)}</span>`:''}</span><small>${phase===3?'✓ ':''}${phase!=null?status(phase)+' · ':''}${u.minutes} мин</small></a>`
}
const group=m=>course.units.filter(u=>u.id.split('.')[0]===m)
function spark(i){
 const g=color(0),o=color(1),slate='#617b78'
 const dot=(x,y,k=0,r=2.6)=>`<circle cx="${x}" cy="${y}" r="${r}" fill="${color(k)}"/>`
 const line=(d,stroke=slate,opts='')=>`<path d="${d}" stroke="${stroke}" stroke-width="1.55" fill="none" ${opts}/>`
 const ring=(x,y,r)=>`<circle cx="${x}" cy="${y}" r="${r}" fill="#087a6910" stroke="${g}" stroke-dasharray="3 2"/>`
 const cluster=(x,y,k)=>[[0,-5],[6,2],[-7,5],[-10,-4],[14,-3]].map(([u,v])=>dot(x+u,y+v,k)).join('')
 const net=([x,a],[y,b])=>a.map(t=>b.map(v=>line(`M${x} ${t}L${y} ${v}`,'#9bafad')).join('')).join('')
 const a=[20,[13,35]],b=[53,[6,24,42]],c=[86,[24]]
 const icons=[
  cluster(25,27,0)+cluster(80,19,1)+line('M6 39C24 7 62 44 97 5'),
  ring(53,23,20)+cluster(47,20,0)+dot(68,16,1)+cluster(83,34,1)+line('M50 24h9M54.5 19.5v9'),
  line('M9 5Q52 78 94 5',g)+line('M16 15L88 43',o)+dot(37,23,1,3.8),
  cluster(25,19,0)+cluster(78,29,1)+line('M66 3L35 45')+line('M53 3L22 45M79 3L48 45',slate,'stroke-dasharray="3 2"'),
  line('M53 5L28 23M53 5L78 23M15 42L28 23L41 42M65 42L78 23L91 42')+[[53,5],[28,23],[78,23],[15,42],[41,42],[65,42],[91,42]].map(([x,y],j)=>dot(x,y,j>4?1:0,4)).join(''),
  line('M3 42C29 42 21 5 38 5S48 42 79 42',g)+line('M28 42C52 42 53 12 70 12S80 42 104 42',o),
  ring(26,26,17)+ring(79,20,17)+cluster(25,26,0)+cluster(78,20,1),
  line('M5 38H32V30H55V17H76V9H101',g)+line('M5 31H24V22H49V25H82V15H101',o)+line('M5 42L98 4',slate,'stroke-dasharray="3 2"'),
  net(a,b)+net(b,c)+[a,b,c].map(([x,ys],j)=>ys.map(y=>dot(x,y,j%2,4.2)).join('')).join('')
 ]
 return `<svg viewBox="0 0 106 48" aria-hidden="true">${icons[i]}</svg>`
}
function hero(){
 let dots=''
 for(let i=0;i<76;i++){
 const x=25+(i*137)%395,y=21+((i*71+i*i*13)%232)
 const v=y-152-65*Math.cos(x/62)
 if(Math.abs(v)<13)continue
 dots+=v<0?`<circle cx="${x}" cy="${y}" r="${i%4+3}" fill="#93ddbb" opacity=".85"/>`:`<rect x="${x}" y="${y}" width="9" height="9" rx="1" transform="rotate(45 ${x} ${y})" fill="#ffb584"/>`
 }
 return `<svg viewBox="0 0 450 280" aria-hidden="true"><defs><pattern id="grid" width="32" height="32" patternUnits="userSpaceOnUse"><path d="M0 32V0H32" fill="none" stroke="#fff" opacity=".12"/></pattern></defs><rect width="450" height="280" fill="url(#grid)"/>${dots}<path fill="none" stroke="#f9faf3" stroke-width="3" d="M0 217 C96 217 98 87 195 87 S290 217 390 217 Q425 217 450 185"/><g stroke="#c1f3c9" stroke-width="1.4" fill="none"><circle cx="266" cy="127" r="44"/><circle cx="266" cy="127" r="67" stroke-dasharray="4 5"/></g><path d="M255 127h22M266 116v22" stroke="white" stroke-width="3"/></svg>`
}
const core=()=>course.units.filter(u=>u.route==='core')
function home(){
 let list=core(),done=list.filter(u=>course.progress[u.id]===3).length
 let next=list.find(u=>course.progress[u.id]!==3&&u.requires.every(d=>course.progress[d]===3))||list[0]
 let modules=[...new Set(list.map(u=>u.id.slice(0,2)))]
 root.innerHTML=`<div class="wrap"><section class="hero"><div><div class="eyebrow">Интерактивный курс　 /　${modules.length} лекций</div><h1>Машинное обучение</h1><p>Меняйте данные, вычисляйте прогноз и проверяйте свои гипотезы на работающих моделях.</p><a class="btn" href="#lesson/${next.id}">${done===list.length?'Повторить':Object.keys(course.progress).length?'Продолжить':'Начать курс'}　${next.id}　→</a></div>${hero()}</section>
 <div class="row spread section"><h2>Основная программа</h2><div class="row"><small>${done} из ${list.length} · около ${num(Math.round(list.reduce((t,v)=>t+v.minutes,0)/6)/10)} ч</small><button id="routes">Маршруты по темам</button></div></div>
 <div class="grid">${modules.map((m,i)=>{
 let items=group(m),n=items.filter(u=>course.progress[u.id]===3).length
 return `<a class="card" href="#chapter/${m}"><div class="row spread"><span class="num">Лекция ${m}</span>${spark(i)}</div><h3>${items[0].module}</h3><div class="foot"><div class="row spread"><small>${items.length} зан. · ${items.reduce((x,v)=>x+v.minutes,0)} мин</small><small>${n} / ${items.length}</small></div>${pct(n,items.length)}</div></a>`}).join('')}</div>
 <h2 class="section">Дополнительные занятия</h2><div class="grid">${['00','X','P'].map(m=>`<a class="card" href="${m==='P'?'#labs':'#chapter/'+m}"><h3>${m==='P'?'Лабораторные работы':m==='X'?'Математика и углубление':m+' · '+group(m)[0].module}</h3><small>${group(m).length} ${m==='P'?'работ':'зан.'} · по выбору →</small></a>`).join('')}</div></div>`
 if(lastRead) $('.hero>div').insertAdjacentHTML('beforeend',`<a class="resume" href="${esc(lastRead)}">К открытому занятию ${unit(lastRead.split('/')[1]).id} ↩</a>`)
 $('#routes').onclick=()=>modal('Тематические маршруты',Object.entries(course.routes).map(([k,v],i)=>`<details class="chapter"><summary>${k}</summary>${v.split(' ').map(id=>line(unit(id),'lesson','#lesson/'+id+'/'+i)).join('')}</details>`).join(''))
}
function chapter(m){
 const items=group(m)
 root.innerHTML=`<div class="wrap"><a href="#home">← Программа</a><h1 class="section">${m==='P'?'Лабораторные работы':items[0].module}</h1><p>${m==='P'?'Лабораторные работы с проверкой функций. Сравнения моделей и выводы сохраняются в вашем отчёте.':items[0].route==='core'?'В теории разберите примеры и иллюстрации. В практике вас ждут задания, вопросы на понимание и Python.':'Дополнительные занятия не влияют на результат основного курса.'}</p><div class="panel annotated">${items.map(u=>line(u)+(u.lead?`<p class="annotation">${inline(u.lead)}</p>`:'')).join('')}</div></div>`
}
function demos(){
 root.innerHTML=`<div class="wrap"><h1>Демонстрации преподавателя</h1><p>Демонстрация начинается с исходных настроек. Расчёты и изменения не сохраняются в профиле студента.</p>${lastRead?`<a class="btn" href="${esc(lastRead)}">← Вернуться к занятию ${unit(lastRead.split('/')[1]).id}</a>`:''}<p>Выберите тему для демонстрации.</p>
 ${[...new Set(course.units.map(u=>u.id.split('.')[0]))].map(m=>`<details class="chapter" ${group(m)[0].route==='core'?'open':''}><summary>${m} · ${group(m)[0].module}</summary>${group(m).map(u=>line(u,'demo')).join('')}</details>`).join('')}</div>`
}
function help(){
 root.innerHTML=`<div class="wrap">${lastRead?`<a href="${esc(lastRead)}">← Вернуться к занятию ${unit(lastRead.split('/')[1]).id}</a>`:''}<h1>Справочник</h1><div class="panel section"><h2>Работа с курсом</h2>
 <p>Основное занятие состоит из двух частей «Теория» и «Практика». Переключатель частей находится в верхней панели рядом с кнопками «Назад» и «Далее». «Далее» открывает следующее занятие. Список «Разделы занятия» в начале теории ведёт к нужному разделу и к интерактиву.</p>
 <p>В занятиях с интерактивом перед ним сказано, что показано на графике, и дано задание. Стрелки делают один шаг, «Пуск» проигрывает шаги подряд. Измените один параметр и нажмите «Сохранить результат», чтобы сравнить два состояния. Кнопка «Прогноз» предлагает угадать, как изменится показатель. Термин с пунктирным подчёркиванием открывает определение. Подсказка стоит у первого упоминания термина на странице.</p>
 <p>Сформулируйте ответ на вопрос в конце теории и раскройте «Сверить свой ответ». Практика начинается с тренировки. Запустите пример и измените параметр или решите короткую задачу до просмотра решения. Для зачёта выполните три задания и ответьте на два вопроса. В отдельных занятиях третье задание требует запустить исправленную функцию. Вводите числа с точкой или запятой. Подсказки открываются по одной. «Проверить» даёт пояснение к одному ответу. Для записи результата нажмите «Проверить всё и сохранить результат». Внизу практики можно получить другой вариант и сохранить наблюдения для отчёта. Дополнительные занятия завершаются записью наблюдения.</p>
 <p>Дополнительные занятия и лабораторные работы открываются с главной страницы и не влияют на результат основного курса. В «Содержании» можно найти занятие по номеру или по теме. В меню «Демонстрация» открывается отдельный режим для преподавателя.</p>
 <p>Редактор запускает локальный Python с правами вашего пользователя. Работайте только с понятным вам кодом. Свои программы можно найти в папке проекта. Меню ⚙ содержит профиль, служебный журнал и выход из сервиса. Журнал записывает действия, ответы системы, ошибки и зависания страницы без текста программ и ответов; если что-то работает не так, скачайте его там и передайте преподавателю.</p>
 <h2>Словарь</h2><input id="search" placeholder="Например, отступ" aria-label="Поиск термина"><div id="terms"></div></div>
 <div class="panel"><h2>Данные и источники</h2>${Object.values(course.sources).map(s=>`<p><a href="${s.url}" target="_blank" rel="noopener">${esc(s.title)}</a> · ${esc(s.license)}<br><small>${esc(s.change)}</small></p>`).join('')}<p><a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a> · <a href="https://creativecommons.org/publicdomain/zero/1.0/">CC0</a> · <a href="/notices">Уведомления</a> · <a href="/katex/LICENSE">KaTeX</a></p></div></div>`
 $('#search').oninput=()=>$('#terms').innerHTML=Object.entries(course.glossary).filter(row=>row.join(' ').toLowerCase().includes($('#search').value.toLowerCase())).map(([term,meaning])=>`<p><strong>${esc(term)}</strong>　${inline(meaning)}</p>`).join('')
 $('#search').oninput()
}
async function remember(c=current){
 if(!c||c.demo||!c.state)return
 clearTimeout(saveTimer)
 await call('remember',{state:c.state,note:c.attempt.note},c)
}
async function navigate(){
 if(busy){toast('Остановите программу перед переходом.');history.replaceState(null,'',current.hash);return}
 let prev=current
 if(prev?.dirty&&!confirm('В редакторе есть несохранённый код. Перейти без сохранения?')){history.replaceState(null,'',prev.hash);return}
 const n=++navEpoch
 stop();clearTimeout(sceneTimer);sceneAbort?.abort();sceneAbort=null;capture(prev)
 restoreReading=!!(lastRead===location.hash||backlinks.get(prev?.hash)===location.hash||viewsForBack)
 viewsForBack=false
 if(prev)await remember(prev)
 if(navEpoch!==n)return
 let [where,key]=location.hash.slice(1).split('/')
 current=null;serial++;dlg.close();root.className='';root.replaceChildren();window.scrollTo(0,0)
 history.replaceState({visited:true},'',location.href)
 enter(location.hash||'#home')
 document.title='MLCourse · Машинное обучение'
 all('header nav a').forEach(a=>a.classList.toggle('active',a.hash==='#'+(where==='lesson'||where==='chapter'||!where?'home':where)))
 if(where!=='demo'&&document.fullscreenElement)await document.exitFullscreen()
 if(where==='cases')return applied()
 if(where==='labs')return chapter('P')
 if(where==='chapter'&&group(key).length)return chapter(key)
 if(where==='demo'&&!key)return demos()
 if(where==='help')return help()
 if(where==='history')return report()
 if((where==='lesson'||where==='demo')&&unit(key))return openLesson(key,where==='demo')
 home()
}
window.onbeforeunload=e=>{if(current?.dirty){e.preventDefault();e.returnValue=''}}
window.onpagehide=()=>remember()
let viewsForBack=false
window.addEventListener('popstate',e=>{viewsForBack=!!e.state?.visited})
window.onhashchange=navigate
function enlarge(e){
 const el=e.target.closest('.mathbox')
 if(el&&root.contains(el))modal('Формула','<div class="mathbox" style="font-size:1.25em;overflow:auto" tabindex="0">'+el.innerHTML+'</div>')
}
root.addEventListener('click',enlarge)
root.addEventListener('keydown',e=>{if(e.key==='Enter')enlarge(e)})

function playLabel(){
 const el=$('#play')
 if(!el)return
 const end=+$('#step').value>=+$('#step').max
 el.textContent=play?'Ⅱ Пауза':end?'↺ Повтор':'▶ Пуск'
 el.title=play?'Приостановить':end?'Повторить с начала':'Воспроизвести шаги'
}
function stop(){clearInterval(play);play=null;playLabel()}
function disabled(b){busy=b;for(let el of all('#codeActions button,#submit,[data-review],#another,[data-tab],#source'))el.disabled=b;if($('#halt'))$('#halt').disabled=!b}
function rerender(delay=90){
 const c=current
 clearTimeout(sceneTimer)
 sceneAbort?.abort();sceneAbort=null
 const n=++serial
 sceneTimer=setTimeout(async()=>{
    const controller=sceneAbort=new AbortController()
    try{
       const result=await call('scene',{state:c.state},c,{signal:controller.signal})
       if(sceneAbort===controller)sceneAbort=null
       if(serial!==n||current!==c)return
       showResult(c,result)
    }catch(e){
       if(sceneAbort===controller)sceneAbort=null
       if(e.name==='AbortError')return
       if(serial===n){stop();c.state=structuredClone(c.scene.state);updateKnobs();toast(e.message)}
    }
 },delay)
}
function updateKnobs(){
 const s=current.state
 for(let el of all('[data-key]')){
   const k=el.dataset.key;el.value=s.params[k]
   if(el.tagName==='INPUT')$('#val-'+k).value=num(+el.value)
 }
 const last=current.scene.stepLimit??current.unit.steps
 $('#step').max=last;$('#step').value=s.t;$('#stepNumber').textContent=s.t+' / '+last
 $('.player').hidden=last===0
 $('#play').disabled=last===0;$('#step').disabled=last===0
 playLabel()
 $('#previous').disabled=s.t===0;$('#next').disabled=s.t>=last
}
function move(t,manual=true,delay=0){
 if(manual)stop()
 current.state.t=Math.min(current.scene.stepLimit??current.unit.steps,Math.max(0,+t))
 const {sweep:key,controls,descending,steps}=current.unit
 if(key){
   const spec=controls[key],pos=descending?steps-current.state.t:current.state.t
   current.state.params[key]=+(spec[2]+pos*spec[4]).toFixed(9)
 }
 const values=current.scene.sweepValues
 if(values)current.state.params[values.key]=values.values[Math.min(current.state.t,values.values.length-1)]
 updateKnobs();rerender(delay)
}
function showResult(c,s){
 c.scene=s;c.state=structuredClone(s.state);c.compare?.()
 $('#modelTitle').textContent=s.title
 const [action,detail]=s.caption||frame(c.unit.engine,s)
 $('#frameTitle').textContent=action
 $('#frameDetail').textContent=detail
 const last=s.stepLimit??c.unit.steps
 $('#frameEnd').textContent=last===0?'Измените настройки под графиком.':s.state.t===last?'Последний шаг.':''
 const angle=$('#angle')
 $('#graphic').innerHTML=charts(s,c.unit.editable,c.unit.id,angle?+angle.value:undefined)
 if(angle)angle.oninput=()=>{$('#graphic .mesh').innerHTML=surface(c.scene,+angle.value)}
 $('#exportPic').hidden=!$('#graphic svg')
 all('#graphic .ribbon button[data-step]').forEach(el=>el.onclick=()=>move(+el.dataset.step))
 for(const el of all('[data-key]')){
   const p=s.state.params,engine=c.unit.engine
   const locked={
     'P.07':['labels','compare'],'P.10':['kind'],'03.03':['schedule'],'03.10':['mode'],'06.08':['mode','out','trim'],'07.02':['labels','compare'],'X.16':['kind'],'11.04':['drop','train'],'11.09':['mode','f','output']
   }
   const hidden=(engine==='expert'&&s.state.t>0&&['a','b'].includes(el.dataset.key))||locked[c.unit.id]?.includes(el.dataset.key)||(engine==='optimize'&&(
       (['noise','batch'].includes(el.dataset.key)&&![1,2,3].includes(p.mode))))||
       (engine==='memory'&&((!p.mode&&el.dataset.key==='f')||(p.mode!==2&&el.dataset.key==='reset')||(p.mode!==1&&el.dataset.key==='output')))||
       (engine==='deep'&&((p.kind!==3&&el.dataset.key==='slope')||(!p.train&&el.dataset.key==='drop')))||
       (engine==='density'&&p.adapt&&el.dataset.key==='h')||
       (engine==='multi'&&p.mode===0&&['a','b','c'].includes(el.dataset.key))||
       (engine==='adaboost'&&p.kind!==1&&['lo','hi'].includes(el.dataset.key))||
       (engine==='robust'&&p.mode!==2&&el.dataset.key==='q')||
       (engine==='svm'&&p.line===0&&['angle','bias'].includes(el.dataset.key))||
       (engine==='quadratic'&&((p.kind!==3&&el.dataset.key==='degree')||(p.kind<2&&el.dataset.key==='gamma')))||
       (engine==='conv'&&(p.source?el.dataset.key==='pixel':el.dataset.key==='digit'))||
       (engine==='logistic_plane'&&!p.mode&&el.dataset.key==='y')||
       (engine==='embedding'&&(p.part?['window','target','eta']:['neg','rate']).includes(el.dataset.key))||
       (engine==='semi'&&!p.mode&&['target','subgroup'].includes(el.dataset.key))||
       (engine==='folds'&&p.mode===1&&el.dataset.key==='blocks')||
       (engine==='tasks'&&((p.kind!==0&&el.dataset.key==='theta')||(p.kind!==3&&el.dataset.key==='k')))
   el.closest('label').hidden=hidden
 }
 $('#settingsTitle').textContent=all('#knobs label:not([hidden])').length?'Настройки интерактива':'Результат шага'
 const noStump=c.unit.engine==='adaboost'&&!s.metrics['Пней']
 // Preserve the saved metric keys while distinguishing full results from the current step.
 const labels=c.unit.engine==='knn'?{'Решение':'Итог по всем k','Перевес A':'Итоговый перевес A'}:
   c.unit.id==='03.12'?{'Без штрафа':'Лучший w без штрафа','Минимум по w':'Лучший w со штрафом','Сумма':'Q при выбранном w'}:{}
 $('#metrics').innerHTML=Object.entries(s.metrics).filter(([,v])=>!noStump||v!=null).map(([k,v])=>`<div><small>${esc(labels[k]??k)}</small><strong>${num(v)}</strong></div>`).join('')
 $('#formula').innerHTML=box(s.formula)
 $('#explain').textContent=s.summary
 const count=c.unit.engine==='backprop'?Math.max(2,s.state.t):s.columns.length
 const visible=row=>noStump?[...row.slice(0,4),row===s.columns?'Начальный вес':row.at(-1)]:c.unit.engine==='robust'&&![1,4].includes(s.state.params.mode)?[row[0],row[2],row[3],row[5]]:c.unit.engine==='memory'&&s.state.params.mode!==1?row.filter((_,i)=>i!==2):row.slice(0,count)
 $('#computation').innerHTML=(s.rows.length?table(visible(s.columns),s.rows.map(visible),s.activeRow??s.active):'')+(s.corpus?'<p>'+s.corpus.map(esc).join(' · ')+'</p>':'')
 if(s.historyTable?.rows.length){
    const h=s.historyTable
    $('#computation').insertAdjacentHTML('beforeend','<h3>'+esc(h.title)+'</h3>'+table(h.columns,h.rows,h.active??h.rows.length-1))
 }
 $('#tablePanel').hidden=!!s.preview||(!s.rows.length&&!s.corpus&&!s.historyTable)
 updateKnobs()
 for(const data of all('#computation .scroll')){
   const row=data.querySelector('tr.active')
   if(row){
     const reveal=()=>{data.scrollTop=Math.max(0,row.getBoundingClientRect().top-data.getBoundingClientRect().top+data.scrollTop-100)}
     if(data.clientHeight)reveal()
     else requestAnimationFrame(reveal)
   }
 }
 const linked=s.activeRow==null&&s.points?.length===s.rows.length
 if(linked)for(let el of all('#computation .scroll:first-child tr[data-i]')){
   el.onmouseenter=()=>highlight(s.rowPoints?.[el.dataset.i]??+el.dataset.i)
   el.onmouseleave=()=>highlight(-1)
 }
 function highlight(i){
   if(!s.clusterMode)all('#graphic .plot:first-child .dot').forEach((el,j)=>{el.style.strokeWidth=i===j?4:'';el.style.stroke=i===j?'#0c1826':''})
 }
 if(s.pixelEditor){
    $('#editMode').hidden=true
    const tables=all('#graphic .matrix table')
    tables.slice(0,2).forEach((el,k)=>el.querySelectorAll('td').forEach((cell,j)=>{
       let id=k?49+j:j
       cell.classList.add('pixel')
       cell.tabIndex=0
       cell.title=k?'Изменить значение ядра':'Изменить пиксель'
       cell.onclick=()=>{
         const input=prompt(k?'Коэффициент от −9 до 9':'Яркость от 0 до 1',cell.textContent)
         if(!input)return
         const value=Number(input.replace(',','.'))
         if(!Number.isFinite(value)||value<(k?-9:0)||value>(k?9:1))return toast('Значение вне диапазона')
         stop();c.undo.push(structuredClone(c.state));$('#undo').disabled=false
         c.state.edits[id]=[value,0,0];rerender(0)
       }
       cell.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();cell.click()}}
    }))
 }
 const plot=$('#graphic svg.edit')
 if(plot){
   if(s.regression&&$('#editMode').options.length>3)$('#editMode').innerHTML='<option value="move">Двигать точки</option><option value="A">Добавить точку</option><option value="drop">Убрать точку</option>'
   if(s.clusterMode){
      const mode=$('#editMode'),choice=mode.value
      mode.querySelector('[value=swap]').textContent='Сменить эталонную метку'
      mode.querySelectorAll('[value^="center"]').forEach(el=>el.remove())
      s.centers.forEach((v,j)=>mode.add(new Option('Задать центр '+(j+1),'center'+j)))
      mode.value=choice;if(!mode.value)mode.value='move'
   }
   const bounds=JSON.parse(plot.dataset.bounds)
   function pos(event){
     const u=new DOMPoint(event.clientX,event.clientY).matrixTransform(plot.getScreenCTM().inverse())
     return [bounds[0]+(bounds[1]-bounds[0])*Math.max(0,Math.min(1,(u.x-bounds[4])/bounds[5])),bounds[2]+(bounds[3]-bounds[2])*Math.max(0,Math.min(1,(bounds[6]-u.y)/bounds[7]))]
   }
   plot.onpointerdown=event=>{
     stop()
     const mode=$('#editMode').value
     let i=event.target.dataset.point
     let point=i!=null?s.points[i]:null
     if(s.clusterMode&&point)point=[point[0],point[1],s.originalLabels[i]]
     let id=point&&mode!=='A'&&mode!=='B'?s.ids[i]:1+Math.max(...s.ids,...Object.keys(c.state.edits).map(Number))
     const before=structuredClone(c.state)
     function apply(value){
       c.state.edits[id]=value
       $('#undo').disabled=false
       c.undo.push(before)
       rerender(0)
     }
     if(mode.startsWith('center')){id=-1-Number(mode.slice(6));c.state.t=0;return apply([...pos(event),0])}
     if(mode==='drop'&&point&&s.points.length>2)return apply(null)
     if(mode==='swap'&&point)return apply([point[0],point[1],1-point[2]])
     if(mode==='A'||mode==='B')return apply([...pos(event),Number(mode==='B')])
     if(mode!=='move'||!point)return
     plot.setPointerCapture(event.pointerId)
     const circle=document.createElementNS('http://www.w3.org/2000/svg','circle')
     circle.setAttribute('r',7);circle.setAttribute('fill',color(point[2]));plot.append(circle)
     plot.onpointermove=e=>{let u=new DOMPoint(e.clientX,e.clientY).matrixTransform(plot.getScreenCTM().inverse());circle.setAttribute('cx',u.x);circle.setAttribute('cy',u.y)}
     plot.onpointerup=e=>{plot.onpointermove=null;plot.onpointerup=null;apply([...pos(e),point[2]])}
   }
 }
 if(linked)all('#graphic .plot:first-child .dot').forEach((el,i)=>{
   const j=s.rowPoints?s.rowPoints.indexOf(i):i
   const row=$('#computation tr[data-i="'+j+'"]')
   el.onmouseenter=()=>row?.classList.add('active')
   el.onmouseleave=()=>{if(j!==s.active)row?.classList.remove('active')}
 })
 clearTimeout(saveTimer)
 saveTimer=setTimeout(()=>remember(c),600)
}
function controls(c){
 const u=c.unit
 $('#knobs').innerHTML=Object.entries(u.controls).map(([k,a])=>`<label>${esc(a[0])} ${a.length===3?`<select data-key="${k}">${a[2].map((x,i)=>`<option value="${i}">${esc(x)}</option>`).join('')}</select>`:`<output id="val-${k}"></output><input data-key="${k}" type="range" min="${a[2]}" max="${a[3]}" step="${a[4]}">`}</label>`).join('')
 if(u.id==='03.09')$('[data-key=mode] option[value="0"]').remove()
 if(u.id==='03.03')$('[data-key=mode] option[value="4"]').remove()
 for(let el of all('[data-key]'))el.oninput=()=>{
    stop()
    if(c.scene.clusterMode&&el.dataset.key==='start')for(let j=1;j<=5;j++)delete c.state.edits[-j]
    if(c.scene.pixelEditor){
      if(el.dataset.key==='pixel')delete c.state.edits[24]
      if(el.dataset.key==='kind')for(let i=49;i<58;i++)delete c.state.edits[i]
    }
    c.state.params[el.dataset.key]=Number(el.value);updateKnobs();rerender(el.tagName==='SELECT'?0:90)
 }
 $('#step').oninput=e=>move(e.target.value,true,90)
 $('#previous').onclick=()=>move(c.state.t-1)
 $('#next').onclick=()=>move(c.state.t+1)
 $('#play').onclick=()=>{
   if(play)return stop()
   if(c.state.t>=(c.scene.stepLimit??u.steps))move(0)
   const tick=()=>{
     if(c.state.t>=(c.scene.stepLimit??u.steps))return stop()
     if(c.state.t===c.scene.state.t)move(c.state.t+1,false)
   }
   play=setInterval(tick,Number($('#speed').value));playLabel()
   $('#speed').onchange=()=>{if(play){clearInterval(play);play=setInterval(tick,Number($('#speed').value))}}
 }
 $('#reset').onclick=()=>{stop();if($('#angle'))$('#angle').value=VIEW_ANGLE;c.state=structuredClone(c.initial);c.undo=[];$('#undo').disabled=true;updateKnobs();rerender(0)}
 $('#undo').onclick=()=>{if(c.undo.length){c.state=c.undo.pop();rerender(0)}$('#undo').disabled=!c.undo.length}
 $('#zoom').onclick=()=>{
   const before=scrollY
   const full=root.classList.toggle('full'),lab=$('.lab')
   $('#zoom').textContent=full?'Вернуться к тексту':'Крупнее'
   if(full){
     c.readY=before;c.placeholder=document.createComment('place')
     lab.before(c.placeholder);$('.study').append(lab);lab.scrollIntoView({block:'start'})
   }else{c.placeholder.replaceWith(lab);scrollTo(0,c.readY)}
 }
 if($('#fullscreen'))$('#fullscreen').onclick=async()=>{if(document.fullscreenElement)await document.exitFullscreen();else await document.body.requestFullscreen()}
 $('#exportData').onclick=()=>download(u.id+'-experiment.json',JSON.stringify({...c.scene,unit:u.id,version:course.version},null,2))
 $('#importData').onclick=()=>$('#importFile').click()
 $('#importFile').onchange=async e=>{
   const f=e.target.files[0];if(!f)return
   if(f.size>4000000)return toast('Выберите JSON одного эксперимента.')
   let record
   try{record=JSON.parse(await f.text())}catch{return toast('Некорректный JSON.')}
   if(record.unit!==u.id||!record.state)return toast('Нужны данные этого занятия.')
   stop();const s=await call('scene',{state:record.state},c)
   if(c===current){c.undo.push(c.state);$('#undo').disabled=false;showResult(c,s);toast(record.version===course.version?'Настройки восстановлены':'Другая версия. Сверьте результат.')}
 }
 $('#exportPic').onclick=()=>{
   let item=$('#graphic svg')
   if(!item)return toast('Для этой таблицы доступна выгрузка данных.')
   const copy=item.cloneNode(true);copy.setAttribute('xmlns','http://www.w3.org/2000/svg')
   download(u.id+'.svg',copy.outerHTML,'image/svg+xml')
 }
 $('#pin').onclick=async()=>{
   let label=prompt('Как назвать результат?',`Результат ${c.pins.length+1}`)
   if(!label)return
   if(c.demo)c.pins.unshift({label,state:structuredClone(c.scene.state),metrics:c.scene.metrics})
   else c.pins=(await call('pin',{label,state:c.scene.state})).pins
   pins(c);toast('Состояние и результаты сохранены')
 }
 pins(c)
}
function sameResult(a,b){
 return Object.keys(a.metrics).every(k=>Object.hasOwn(b.metrics,k)&&num(a.metrics[k])===num(b.metrics[k]))
}
function pins(c){
 const box=$('#pins')
 box.hidden=!c.pins.length
 box.innerHTML=`<h3>Сравнение</h3><div class="row"><select id="pinA" aria-label="Первый результат"></select><select id="pinB" aria-label="Второй результат"></select><button id="recover">Восстановить первый</button></div><div id="differences"></div>`
 if(!c.pins.length)return
 const options=c.pins.map((p,i)=>`<option value="${i}">${esc(p.label)}</option>`).join('')
 $('#pinA').innerHTML=options;$('#pinB').innerHTML='<option value="-1">Текущий</option>'+options
 const compare=()=>{
    let a=c.pins[+$('#pinA').value],b=c.pins[+$('#pinB').value]||c.scene
    $('#differences').innerHTML=table(['Показатель',a.label,b.label||'Текущий'],[...Object.keys(a.metrics).map(k=>[k,a.metrics[k],b.metrics[k]]),...Object.keys(a.state.params).map(k=>[c.unit.controls[k][0],a.state.params[k],b.state.params[k]])])
 }
 $('#pinA').onchange=$('#pinB').onchange=compare
 $('#recover').onclick=async()=>{
    stop();clearTimeout(sceneTimer);sceneAbort?.abort();sceneAbort=null
    const n=++serial,pin=c.pins[+$('#pinA').value]
    const result=await call('scene',{state:pin.state},c)
    if(c!==current||n!==serial)return
    showResult(c,result)
    if(!sameResult(pin,result))toast('Интерактив обновлён. На графике новый расчёт, в сравнении остались сохранённые числа.')
 }
 c.compare=compare;compare()
}
function chapterText(u){
 let out='',lines=[]
 function flush(){if(lines.length)out+=paper(lines.splice(0).join('\n'))}
 for(const {kind,content} of u.blocks){
   if(kind==='figure'){flush();out+=illustration(content)}
   if(kind==='scheme'){flush();out+='<ol class="scheme">'+content.map(step=>'<li>'+esc(step)+'</li>').join('')+'</ol>'}
   if(['heading','text','formula'].includes(kind))lines.push(content)
 }
 flush()
 return out
}
function placeSections(c){
 const u=c.unit
 if(c.demo)return
 const lab=$('.lab'),ex=$('#explanation')
 if(lab)$('#insertLab').append(lab)
 setupFigures(ex)
 const toc=$('#localContents')
 const headings=all('#explanation>h3,#explanation>.mini h3,#explanation>.derivation>h3,#modelTitle,#conclusion')
 headings.forEach((el,i)=>{
   const button=document.createElement('button')
   button.textContent=el.id==='modelTitle'?'Интерактив':el.textContent
   button.onclick=()=>{toc.open=false;el.scrollIntoView({block:'start'});el.tabIndex=-1;el.focus({preventScroll:true})}
   toc.append(button)
 })
}
// Pages of a lesson. Python lives inside the practice page; demos keep a separate code page.
function pagesOf(c){
 const u=c.unit
 return c.demo?[['theory','Сценарий'],['code','Python']]:u.lab?[['theory','Задача'],['tasks','Программа']]:[['theory','Теория'],['tasks','Практика']]
}
function sourcesLine(u){
 const own=course.sources['teaching_'+u.reading.ref]
 return `<p class="sources">${own?`Источник: <a href="${own.url}" target="_blank" rel="noopener">${esc(own.title)}</a> · `:''}<a href="#help">Все источники и лицензии</a></p>`
}
async function openLesson(key,demo=false,newTry=false){
 const expected=location.hash
 const r=await api(demo?'demo':newTry?'new':'open',{unit:key})
 if(location.hash!==expected)return
 if(r.progress)course.progress=r.progress
 const c=current={...r,demo,hash:location.hash,undo:[]},u=c.unit,a=c.attempt

 const interactive=u.interactive!==false
 let result
 if(interactive){
   const initial=await call('scene',{state:{seed:demo?0:a.seed}})
   c.initial=structuredClone(initial.state)
   result=Object.keys(a.state).length?await call('scene',{state:a.state}):initial
 }
 if(current!==c)return
 const {part:m}=itinerary(c)
 document.title=key+' · '+u.title+' — MLCourse'
 const back=backlinks.get(c.hash)
 root.className=demo?(interactive?'demo':'demo staticLesson'):''
 root.innerHTML=`${directions(c)}<div class="row spread breadcrumb"><a class="crumbLink" href="${demo?'#demo':'#chapter/'+m}">← ${demo?'Демонстрации':esc(u.module)}</a>
 <div class="row">${back?`<a id="lessonReturn" href="${esc(back)}">↩ Вернуться к ${unit(back.split('/')[1]).id}</a>`:''}
 ${itinerary(c).custom?`<a href="#${demo?'demo':'lesson'}/${key}">Выйти из маршрута</a>`:''}${demo?`<a class="btn" id="leaveDemo" href="${esc(lastRead||'#lesson/'+key)}">← ${lastRead?'К занятию '+lastRead.split('/')[1]:'Открыть занятие '+key}</a><button id="fullscreen">На весь экран</button>`:''}</div></div>
 <div class="row spread intro"><h1>${key}　${esc(u.title)}</h1><span class="muted" id="phase">${demo?'Демонстрация · без сохранения':status(course.progress[key])+' · '+u.minutes+' мин'}</span></div>
 <div class="study">${demo?'':`<aside id="rail" aria-label="Занятия раздела">${rail(c)}</aside>`}<div class="reading" tabindex="-1"><div class="panel">
 <div id="theory" data-page>
 ${!demo?`<details id="localContents"><summary>Разделы занятия</summary></details>`:''}
 ${!demo&&u.recap.length?`<details class="compact"><summary>Полезно вспомнить · ${u.recap.length}</summary>${u.recap.map(d=>line(unit(d.id))+'<p>'+inline(d.body)+'</p>').join('')}</details>`:''}
 ${u.lab?`<p class="lead">${inline(u.lead)}</p><h2>Задача</h2><p>${esc(u.lab)}</p>`:''}
 ${demo&&interactive?`<button id="reveal">Открыть объяснение</button> <button id="conceal">Скрыть ответ</button><details class="compact"><summary>Подготовка демонстрации · 3–7 мин</summary><p>Перед демонстрацией повторите ${u.requires.join(', ')||'входные понятия'}. 1 мин на обсуждение, 2–4 мин на эксперимент, 1 мин на проверку по формуле. Сравните с другим набором параметров и обсудите частую ошибку.</p></details>`:''}
 <div class="paper" id="explanation" ${demo&&interactive?'hidden':''}>${chapterText(u)}
 ${demo||!interactive?'':`<section class="studyGuide"><h3 id="guideTitle">Интерактив</h3><p><strong>На графике.</strong> ${inline(u.reading.guide)}</p>${u.experiment?'<p><strong>Задание.</strong> '+inline(u.experiment)+'</p>':''}</section><div id="insertLab"></div>`}
 ${u.details.map(derivation).join("")}
 ${u.pitfall?`<div class="warn"><strong>Частая ошибка</strong><p>${inline(u.pitfall)}</p></div>`:''}</div>
 ${demo&&interactive?`<h3>Проверьте на интерактиве</h3><p>${inline(u.reading.guide)}</p><p>${inline(u.experiment)}</p><button class="inspectModel">Перейти к интерактиву</button>`:''}
 ${u.predict?selfCheck(demo?'Вопрос для обсуждения':'Вопрос для самопроверки',u.predict,u.reading.answer):''}
 ${!demo?`<section class="takeaway"><h3 id="conclusion">Итоги занятия</h3><p>${inline(u.reading.result)}</p></section>${sourcesLine(u)}
 <button class="primary toPractice" data-goto="tasks">${u.lab?'К программе →':'К практике →'}</button>`:''}
 </div>
 ${demo?'<div id="code" data-page hidden></div>':'<div id="tasks" data-page hidden></div>'}</div>
 </div>${interactive?`<aside class="lab" tabindex="-1"><div class="panel">
 <div class="eyebrow">Интерактив</div>
 <div class="row spread"><h2 id="modelTitle"></h2><div class="row"><button id="zoom">Крупнее</button><button id="reset">Сначала</button></div></div>
 <section class="timeline"><div class="player"><button id="previous" title="Шаг назад" aria-label="Шаг назад">‹</button><button id="play" title="Воспроизвести шаги">▶ Пуск</button><button id="next" title="Шаг вперёд" aria-label="Шаг вперёд">›</button><input id="step" aria-label="Шаг интерактива" type="range" min="0" max="${u.steps}"><small id="stepNumber"></small><select id="speed" aria-label="Скорость"><option value="2400">½×</option><option value="1200" selected>1×</option><option value="600">2×</option></select></div>
 <div class="frame"><strong id="frameTitle"></strong> <span id="frameDetail"></span> <small id="frameEnd"></small></div></section>
 <div class="figure" id="graphic"></div>
 ${u.engine==='optimize'?`<label class="rotate">Повернуть поверхность<input id="angle" type="range" min="-180" max="180" value="${VIEW_ANGLE}"></label>`:''}
 <div class="row" ${u.editable?'':'hidden'}><select id="editMode" aria-label="Редактирование"><option value="move">Двигать точки</option><option value="A">Добавить A</option><option value="B">Добавить B</option><option value="swap">Сменить класс</option><option value="drop">Убрать точку</option></select><button id="undo" disabled>Отменить правку</button></div>
 <h3 id="settingsTitle" tabindex="-1">Параметры</h3>
 <div class="knobs" id="knobs"></div>
 <div id="formula"></div><div class="metrics" id="metrics"></div><p id="explain" class="muted"></p>
 ${!demo&&u.tasks.length?'<div id="predictBox"><button id="predict">Прогноз</button><div id="forecast"></div></div>':''}
 ${!demo&&u.bonus?.live?'<div id="liveBonus"></div>':''}
 <details id="tablePanel" open><summary>Вычисления</summary><div id="computation"></div></details>
 <div class="row"><button id="pin">Сохранить результат</button><button id="exportData">Данные ↓</button><button id="importData">Воспроизвести</button><input id="importFile" type="file" accept=".json" hidden><button id="exportPic">График ↓</button></div><div id="pins"></div>
 </div></aside>`:''}</div>`
 placeSections(c)
 if(demo)setupFigures($('#explanation'))
 illustrate(key,$('#explanation .derivation'))
 $('#contents').onclick=()=>contents(c)
 $('#topLesson').onclick=()=>window.scrollTo(0,0)
 function jump(target){
   const el=$(target)
   el.scrollIntoView({block:'start'});el.focus({preventScroll:true})
   el.getAnimations().forEach(a=>a.cancel())
   if(!matchMedia('(prefers-reduced-motion: reduce)').matches)el.animate([{outline:'3px solid #228778'},{outline:'3px solid transparent'}],{duration:1200})
 }
 if($('.inspectModel'))$('.inspectModel').onclick=()=>jump('.lab')
 if(!demo)all('#theory .item').forEach(el=>el.onclick=()=>backlinks.set(el.hash,c.hash))
 alignRail()
 if(demo&&interactive)$('#conceal').onclick=()=>{
   const hidden=root.classList.toggle('conceal')
   $('#conceal').textContent=hidden?'Показать ответ':'Скрыть ответ'
 }
 if(demo&&interactive)$('#reveal').onclick=()=>{$('#explanation').hidden=!$('#explanation').hidden;$('#reveal').textContent=$('#explanation').hidden?'Открыть объяснение':'Скрыть объяснение'}
 c.state=result?.state??{}
 if(interactive){
   c.scene=result
   controls(c);showResult(c,result)
 }
 tasks(c);editor(c);inlineTerms()
 if($('#predict'))$('#predict').onclick=()=>predict(c)
 if($('#another'))$('#another').onclick=async()=>{if(c.dirty)return toast('Сохраните программу перед сменой варианта.');if(!confirm('Начать новый вариант заданий? Текущая попытка сохранится в отчёте, статус занятия не изменится.'))return;await remember();stop();await openLesson(key,false,true)}
 all('[data-tab]').forEach(x=>x.onclick=()=>{if(root.classList.contains('full'))$('#zoom').click();if(!busy)switchView(x.dataset.tab)})
 all('[data-goto]').forEach(x=>x.onclick=()=>switchView(x.dataset.goto))
 goTab(newTry?'tasks':'theory')
 if(newTry)$('.intro').scrollIntoView({block:'start'})
 else resumeView(c)
}
function switchView(name){
 if(name===tab)return
 stop()
 const y=current.positions??={}
 y[tab]=scrollY
 goTab(name)
 if(y[name]!=null)scrollTo(0,y[name])
 else $('.intro').scrollIntoView({block:'start'})
}
function goTab(name){
 changeView(name)
 tab=name
 if(course.pilot&&current&&!current.demo)call('activity',{action:'view'})
 all('[data-page]').forEach(x=>x.hidden=x.id!==name)
 all('[data-tab]').forEach(x=>{x.classList.toggle('current',x.dataset.tab===name);x.setAttribute('aria-pressed',x.dataset.tab===name)})
}


function progress(c,values){
 course.progress=values
 if($('#rail')){$('#rail').innerHTML=rail(c);alignRail()}
 $('#phase').textContent=status(values[c.unit.id])+' · '+c.unit.minutes+' мин'
}
function editor(c){
 const u=c.unit,required=u.tasks.find(q=>q.codeRequired)
 // In a lesson the editor sits inside the practice page: in the warm-up or under the required task.
 const host=c.demo?$('#code'):$('#pythonBox')
 const guided=u.example&&!u.reading.code&&!required&&!c.demo
 const original=guided?u.example.code:u.reading.code
 const intro=c.demo?'<p>'+inline(u.reading.python||u.reading.guide||u.reading.result)+'</p>':
   u.lab?'':required?'<p>В функции solve замените None выражением через аргументы. При запуске проверим ещё три набора значений.</p>':
   guided?`<p>${esc(u.example.story)} ${esc(u.example.question)}</p><p>Оцените результат, затем запустите программу. Измените одно исходное число и проверьте, как оно влияет на результат.</p>`:
   '<p>'+inline(u.reading.python||'Запустите расчёт, затем измените один входной параметр и объясните изменение числа в выводе.')+'</p>'
 host.innerHTML=`${intro}
 <textarea id="source" class="code" spellcheck="false" wrap="off" aria-label="Программа Python" ${c.demo?'readonly':''}></textarea>
 ${c.demo?'':`<div id="codeActions" class="row"><button id="run" class="primary">▶ Запустить</button>${u.lab?'<button id="assess">Проверить функцию</button>':''}<button id="halt" disabled>Стоп</button><button id="save">Сохранить</button><button id="reload">Перечитать</button><button id="folder">Папка</button><button id="selectEdit">К правке</button>${original?`<button id="originalCode" hidden>Исходный пример</button>`:``}</div>
 <small id="file"></small><p class="compact">Программа выполняется с вашими правами на этом компьютере. Запускайте только знакомый код. Лимит ${u.lab?60:20} с.</p>
 <pre class="script" id="console" role="status">Здесь появится результат запуска.</pre>
 <div class="row"><button id="outputFolder" hidden>Файлы запуска</button></div>
 ${guided?`<details class="reason"><summary>Сверить исходный расчёт</summary><p>${esc(u.example.reason)} Для исходных чисел получается ${esc(u.example.answer)}.</p></details>`:''}`}`
 const area=$('#source')
 area.value=c.source.text
 if(c.demo)return
 if(!required&&!u.lab)area.style.height=Math.min(16,area.value.trimEnd().split('\n').length+1)*23+28+'px'
 const update=()=>{
    c.dirty=area.value!==c.source.text
    if(original)$('#originalCode').hidden=area.value===original
    $('#file').textContent=(c.dirty?'Есть изменения · ':'')+c.source.path
 }
 area.oninput=update;update()
 if(original)$('#originalCode').onclick=()=>{
   if(!confirm('Вернуть исходный пример в редактор? При запуске или сохранении он заменит вашу программу на диске.'))return
   area.value=original;area.dispatchEvent(new Event('input',{bubbles:true}))
 }
 area.onkeydown=e=>{
   if(e.key==='Tab'&&!e.shiftKey){e.preventDefault();area.setRangeText('    ',area.selectionStart,area.selectionEnd,'end');update()}
 }
 const select=()=>{
    const i=area.value.search(/None|raise NotImplementedError|# TODO|result = |state\["t"\]/)
    if(i<0)return area.focus()
    area.focus();area.setSelectionRange(i,area.value.startsWith('None',i)?i+4:area.value.indexOf('\n',i))
    area.scrollTop=Math.max(0,(area.value.substring(0,i).split('\n').length-6)*22)
 }
 $('#selectEdit').onclick=select
 $('#folder').onclick=()=>call('folder')
 $('#outputFolder').onclick=()=>call('folder',{job:c.job})
 $('#reload').onclick=async()=>{
    if(c.dirty&&!confirm('Заменить изменения текстом с диска?'))return
    c.source=await call('source');area.value=c.source.text;update()
 }
 const save=async()=>{
    const src=await call('save',{text:area.value,hash:c.source.hash},c)
    c.source=src;update()
 }
 $('#save').onclick=async()=>{await save();toast('Программа сохранена')}
 const run=async checking=>{
   if(busy)return
   disabled(true)
   const log=$('#console')
   try{
     await save()
     $('#outputFolder').hidden=true
     let j=await call('run',{checking},c)
     c.job=j.id
     while(j.status==='running'){
       log.textContent='Выполняется…\n'+j.output
       await new Promise(resolve=>setTimeout(resolve,200))
       j=await call('job',{job:c.job},c)
     }
     let state={ok:'Готово',timeout:'Время истекло',cancelled:'Остановлено',error:'Ошибка'}[j.status]
     log.textContent=state+' · '+j.duration+' с\n'+j.output
     $('#outputFolder').hidden=false
     if(j.passed){progress(c,(await api('course')).progress);toast('Функция прошла проверку. Добавьте выводы в отчёт.')}
     if(required)$('#codeStatus').textContent=j.status==='ok'?'Есть результат. Проверьте ответы.':'Исправьте программу и запустите ещё раз.'
   }finally{disabled(false)}
 }
 $('#run').onclick=()=>run(false)
 if(u.lab)$('#assess').onclick=()=>run(true)
 $('#halt').onclick=()=>c.job&&call('stop',{job:c.job})
}
function tasks(c){
 if(c.demo)return
 const u=c.unit,a=c.attempt,{list,at,to}=itinerary(c),next=list[at+1]
 const required=u.tasks.find(q=>q.codeRequired)
 const notes=`<section class="notes"><h3>Наблюдения</h3><p>Опишите, что вы изменили, как поменялся результат и почему. Текст сохраняется на этом компьютере и входит в отчёт.</p><textarea maxlength="6000" id="note" rows="7" aria-label="Наблюдения"></textarea>
 ${u.route==='extra'?'<button class="primary" id="reflect">Завершить занятие</button>':'<button id="writeNote">Сохранить наблюдения</button>'}</section>`
 const warmup=required?`<section class="warmup"><h3>Попробуйте посчитать самостоятельно</h3>
   <p>${esc(u.example.story)} <strong>${esc(u.example.question)}</strong></p>
   <details class="reason"><summary>Сверить решение на этих числах</summary><p>${esc(u.example.reason)}</p><pre class="script">${esc(u.example.code)}</pre><p>Результат — ${esc(u.example.answer)}.</p></details></section>`:
   `<section class="warmup"><h3>Попробуйте в Python</h3><div id="pythonBox"></div></section>`
 if(!u.tasks.length){
   $('#tasks').innerHTML=u.lab?`<h2>Напишите и проверьте функцию</h2><p>${esc(u.lab)}</p><p>Замените return None в solve и запустите пример. Кнопка «Проверить функцию» проверит форму и значения на новых данных.</p><div id="pythonBox"></div><p>${inline(u.reading.result)}</p>${notes}`:
     `<h2>Сравните результаты и объясните различие</h2><p>${inline(u.experiment)}</p><p>${u.interactive!==false?'Сохраните в теории два состояния интерактива или измените параметр в программе. ':''}Для завершения запишите наблюдение и его причину. Нужно не меньше 20 знаков.</p>${warmup}${notes}`
 }else{
   const commonStory=u.tasks.every(q=>q.story===u.tasks[0].story)?u.tasks[0].story:''
   $('#tasks').innerHTML=`<div class="practiceIntro"><h2>${esc(u.reading.practice)}</h2>
   <p>${required?'Сначала потренируйтесь на примере. В третьем задании нужно дописать и запустить функцию.':'Начните с короткого расчёта в Python или сразу переходите к заданиям.'} Для зачёта выполните три задания и верно ответьте на два вопроса.</p>
   <button id="toExercises">К самостоятельным заданиям ↓</button></div>
   ${warmup}
   <section id="exercises"><h2 tabindex="-1">Самостоятельные задания</h2>
   ${commonStory?`<p>${esc(commonStory)}</p>`:''}
   <p>Достаточно четырёх знаков после запятой. Проверяйте себя по ходу работы. В конце нажмите «Проверить всё и сохранить результат».</p>`+u.tasks.map((q,i)=>`<div class="task">
   <h3>${i+1} · ${q.codeRequired?'Завершите программу':['Вычислите ответ','Объясните результат','Примените метод'][i]}</h3>
   ${commonStory?'':`<p>${esc(q.story)}</p>`}<p><strong>${esc(q.question)}</strong>${i===1?' Объясните себе, чем определяется результат. При желании запишите объяснение в наблюдениях.':''}</p>
   ${q.codeRequired?'<div id="pythonBox"></div>':''}<div class="row">
   ${q.codeRequired?'<small id="codeStatus">Запустите программу для этого варианта.</small>':`<input id="answer${i}" aria-label="Ответ ${i+1}" placeholder="Число" value="${esc(a.answers[i]??'')}">`}
   <button data-review="${i}">Проверить</button><button data-hint="${i}">Подсказка</button></div><div id="hint${i}"></div><div id="result${i}" role="status"></div></div>`).join('')+
   (u.choices||[]).map((q,i)=>`<div class="task choice"><h3>${4+i} · Выберите ответ</h3><p><strong>${inline(q.question)}</strong></p><div class="stack">${q.options.map((o,j)=>`<label><input type="radio" name="choice${i}" value="${j}" ${String(a.answers['c'+i])===String(j)?'checked':''}> ${inline(o)}</label>`).join('')}</div><button data-review="${u.tasks.length+i}">Проверить</button><div id="why${i}" role="status"></div></div>`).join('')+
   `<button class="primary" id="submit">Проверить всё и сохранить результат</button><div id="afterCheck" role="status"></div></section>
   <div class="variant row"><button id="another">Новый вариант заданий</button><small>Изменятся числа в заданиях. Статус занятия и прошлые попытки сохранятся.</small></div>${notes}`
   $('#toExercises').onclick=()=>{
     const heading=$('#exercises h2')
     heading.scrollIntoView({block:'start'});heading.focus({preventScroll:true})
   }
 }
 $('#note').value=a.note
 $('#note').oninput=e=>{a.note=e.target.value;clearTimeout(saveTimer);saveTimer=setTimeout(()=>remember(c),600)}
 if($('#reflect'))$('#reflect').onclick=async()=>{progress(c,(await call('reflection',{note:a.note})).progress);toast('Наблюдение записано')}
 if($('#writeNote'))$('#writeNote').onclick=async()=>{await remember();toast('Наблюдения сохранены')}
 if(u.bonus?.live)bonus(c,u.bonus)
 if(!u.tasks.length)return
 if(u.bonus&&!u.bonus.live)bonus(c,u.bonus)
 $('#tasks').append($('#tasks .notes'),$('.variant'))
 all('#exercises .task').forEach(el=>el.addEventListener('input',()=>{
    const feedback=el.querySelector('[id^=result],[id^=why]')
    feedback.className='';feedback.textContent=''
    $('#afterCheck').replaceChildren()
 }))
 all('[data-hint]').forEach(x=>x.onclick=async()=>{
   let i=x.dataset.hint,h=await call('hint',{stage:i})
   x.textContent=['Подсказать ход решения','Показать формулу','Показать пример решения','Все подсказки открыты'][h.level-1]
   x.disabled=h.level===4
   const hint=$('#hint'+i)
   const label=['Данные','Идея','Запись в Python','Пример на других данных'][h.level-1]
   hint.innerHTML=`<div class="note"><strong>${label} · ${h.level} из 4</strong><p style="white-space:pre-wrap">${esc(h.hint)}</p></div>`
 })
 // Local feedback is formative. Only a full check records progress.
 all('[data-review]').forEach(x=>x.onclick=()=>checkAnswers(Number(x.dataset.review)))
 $('#submit').onclick=()=>checkAnswers()
 async function checkAnswers(only=null){
   let answers=Object.fromEntries(u.tasks.map((q,i)=>[i,$('#answer'+i)?.value||'']))
   let picked=Object.fromEntries((u.choices||[]).map((q,i)=>[i,$(`input[name=choice${i}]:checked`)?.value]).filter(([,v])=>v!=null))
   let r=await call(only===null?'check':'review',{answers,choices:picked,job:c.dirty?null:c.job},c)
   if(current!==c)return
   ;(r.choices||[]).forEach((v,i)=>{
      if(only!==null&&only!==i+u.tasks.length)return
      const el=$('#why'+i)
      el.className='feedback'+(v?'':' bad')
      el.textContent=(v?'✓ ':'')+r.why[i]
   })
   r.verdict.forEach((v,i)=>{
      if(only!==null&&only!==i)return
      const el=$('#result'+i)
      el.className='feedback'+(v?'':' bad')
      const message=v?'✓ Верно. ':u.tasks[i].codeRequired?'Проверьте выражение и запустите функцию заново. ':answers[i].trim()?'Пересчитайте ответ. ':'Введите ответ.'
      el.textContent=message+(v||answers[i].trim()||u.tasks[i].codeRequired?r.reasoning[i]:'')
   })
   if(only!==null)return
   progress(c,r.progress)
   const done=r.verdict.every(Boolean)&&(r.choices||[]).every(Boolean)
   $('#afterCheck').innerHTML=done?`<p class="feedback">Все ответы верны. Занятие освоено.</p>${next?`<a class="btn primary" href="${to(next.id)}">Следующее занятие · ${next.id} →</a>`:'<a class="btn primary" href="#home">К программе курса →</a>'}`:''
   if(done)toast('Все ответы верны. Занятие освоено.')
   else{
     const pending=all('#exercises .task:has(.bad)')
     $('#afterCheck').innerHTML=`<button id="retry">Вернуться к заданию ${all('#exercises .task').indexOf(pending[0])+1} ↑</button> Осталось выполнить заданий — ${pending.length}.`
     $('#retry').onclick=()=>{pending[0].scrollIntoView();pending[0].querySelector('input,textarea').focus({preventScroll:true})}
   }
 }
}
function reportBody(data){
 let n=core().filter(u=>data.progress[u.id]===3).length
 const date=t=>new Date(t*1000).toLocaleString('ru-RU')
 const who=data.profile?.name?`<p><strong>Обучающийся:</strong> ${esc(data.profile.name)}${data.profile.email?' · '+esc(data.profile.email):''}</p>`:''
 return `<h1>Машинное обучение · отчёт</h1>${who}<p>MLCourse ${course.version} · ${new Date().toLocaleDateString('ru-RU')} · основная программа ${n} из ${core().length}</p>
 <div class="panel"><h2>Прогресс</h2>${table(['Занятие','Тема','Результат'],course.units.filter(i=>i.route==='core'||i.id in data.progress).map(i=>[i.id,i.title,status(data.progress[i.id])]))}</div>
 <h2 class="section">Попытки · ${data.attempts.length}</h2>${data.attempts.map(a=>`<section class="panel"><h3>${a.unit} · ${esc(unit(a.unit)?.title||'')}</h3><small>${date(a.created)} · №${a.id} · вариант ${a.seed} · ${status(a.phase)} · версия ${a.revision}</small><p>Уровни подсказок по пунктам　${[0,1,2].map(i=>JSON.parse(a.hints)[i]||0).join(' / ')}</p><p style="white-space:pre-wrap">${esc(a.note)}</p>${a.code?`<pre class="script">${esc(a.code)}</pre>`:""}</section>`).join('')}
 <h2 class="section">Сохранённые результаты</h2>${data.pins.map(p=>`<section class="panel"><h3>${p.unit} · ${esc(p.label)}</h3><p>${date(p.created)} · шаг ${p.state.t} · вариант ${p.state.seed}</p><p>${esc(Object.entries(p.state.params).map(([k,v])=>k+' = '+num(v)).join(', '))}</p>${table(['Показатель','Значение'],Object.entries(p.metrics))}${p.figure?`<div class="shot">${p.figure}</div>`:''}</section>`).join('')}`
}
async function report(){
 let data={},body='',epoch=0
 root.innerHTML=`<div class="wrap report"><div class="panel noprint" id="reportOptions">
 <div class="row"><label><input id="also" type="checkbox" checked> Дополнения и работы</label><label><input id="notesOpt" type="checkbox" checked> Наблюдения</label>
 <label><input type="checkbox" id="codeOpt"> Мой код</label><label><input type="checkbox" id="drawOpt" checked> Результаты с графиками</label></div>
 <div class="row section"><button id="html">Скачать HTML</button><button id="json">JSON с состояниями</button><button id="print">Печать / PDF</button></div></div><div id="preview"></div></div>`
 const refresh=async()=>{
    const mine=++epoch
    const preview=$('#preview'), buttons=all('#reportOptions button')
    buttons.forEach(el=>el.disabled=true)
    const opt={extra:$('#also').checked,notes:$('#notesOpt').checked,code:$('#codeOpt').checked,draw:$('#drawOpt').checked}
    const raw=await api('report',{code:opt.code})
    const include=id=>opt.extra||unit(id)?.route==='core'
    const attempts=raw.attempts.filter(a=>include(a.unit))
    if(!opt.notes)attempts.forEach(a=>delete a.note)
    const pins=raw.pins.filter(p=>opt.draw&&include(p.unit))
    const progress=Object.fromEntries(Object.entries(raw.progress).filter(([id])=>include(id)))
    for(const p of pins){
      if(epoch!==mine||!preview.isConnected)return
      try{
        const s=await api('scene',{unit:p.unit,state:p.state})
        p.figure=sameResult(p,s)?charts(s,false,p.unit):'Интерактив изменился. Сохранены исходные числа без повторно рассчитанного графика.'
      }catch{p.figure='Состояние создано в другой версии.'}
    }
    if(epoch!==mine||!preview.isConnected)return
    data={profile:raw.profile,progress,attempts,pins,date:new Date().toISOString()}
    body=reportBody(data);preview.innerHTML=body
    buttons.forEach(el=>el.disabled=false)
 }
 $('#reportOptions').onchange=refresh
 await refresh()
 if(!$('#html'))return
 $('#print').onclick=()=>window.print()
 $('#json').onclick=()=>download('MLCourse.json',JSON.stringify({version:course.version,...data},(k,v)=>k==='figure'?undefined:v,2))
 $('#html').onclick=()=>download('MLCourse.html',`<!doctype html><html lang="ru"><meta charset="utf-8"><title>Отчёт MLCourse</title><style>pre{white-space:pre-wrap}svg{width:100%;max-height:430px}.observations{display:grid;grid-template-columns:repeat(6,1fr)}.observations span{display:block}.observations .mistake{color:#994411}.observations .alarm{border-top:3px solid #183735}.bars div{display:flex;gap:12px}.bars b{height:8px}.swatch{display:inline-block;width:10px;height:10px}body{font:16px/1.5 system-ui;max-width:900px;margin:auto;padding:2em;color:#183735;overflow-wrap:anywhere}table{border-collapse:collapse;width:100%}td,th{padding:6px;border-bottom:1px solid #ccc;text-align:left}section,tr{break-inside:avoid}h2{margin-top:2em;color:#086456}</style>${body}</html>`,'text/html')
}
$('#options').onclick=async()=>{
 if(busy||current?.dirty)return toast('Закончите запуск и сохраните программу.')
 const {preview}=await api('storage'),log=await api('journal',{action:'info'}),me=course.profile||{}
 modal('MLCourse　'+course.version,`<h3>Профиль</h3><p>${esc(me.name||'Не указан')}${me.email?' · '+esc(me.email):''}　<button id="editProfile">Изменить</button></p>
 <h3>Служебный журнал · ${num(Math.round(log.bytes/1024))} КБ</h3><p>Журнал записывает переходы по курсу, действия, ответы системы, ошибки и зависания страницы. Текст программ, выводов и ответов в него не попадает. Перед отправкой проверьте содержимое файла. В нём есть имя, почта, если она указана, и локальные пути.</p>
 <div class="row"><button id="journalSave">Скачать журнал</button>${log.canOpen?'<button id="journalFolder">Открыть папку</button>':''}</div><small>${esc(log.folder)}</small>
 <h3>Данные курса</h3>${course.tray?'<p><strong>MLCourse работает в области уведомлений Windows.</strong> Если закрыть вкладку, курс можно открыть двойным щелчком по значку у часов. Значок может быть под стрелкой. Правый щелчок открывает меню управления.</p>':''}<p>Рабочие файлы хранятся локально. При сбросе создаётся резервная копия базы. Программы и файлы запусков остаются на диске.</p>
 <details><summary>Предыдущие запуски · ${preview.length} · ${num(preview.reduce((s,p)=>s+p[2],0)/1024)} КБ</summary>
 ${table(['Занятие','Запуск','Байт'],preview)}<button id="clean">Очистить перечисленные журналы и копии</button></details>
 <div class="row section"><button id="clear">Сбросить прогресс</button><button id="exit">Завершить сервис</button></div>`)
 $('#editProfile').onclick=()=>profileForm(false)
 $('#journalSave').onclick=async()=>{const r=await api('journal',{action:'export'});download('MLCourse-журнал.jsonl',r.text,'application/x-ndjson')}
 if($('#journalFolder'))$('#journalFolder').onclick=()=>api('journal',{action:'folder'})
 $('#clean').onclick=async()=>{if(confirm('Удалить копии кода и вывод перечисленных запусков?')){const r=await api('storage',{preview,delete:true});dlg.close();toast(r.deleted===undefined?'Список изменился. Откройте настройки снова.':'Очищено запусков　'+r.deleted)}}
 $('#clear').onclick=async()=>{
   const confirm=prompt('Введите СБРОС, чтобы обнулить учебные результаты. Профиль и служебный журнал сохранятся.')
   if(confirm!=='СБРОС')return
   await remember();current=null;stop();const r=await api('reset',{confirm});course.progress={};views.clear();backlinks.clear();lastRead=null
   history.replaceState(null,'','#home');await navigate();toast('Копия сохранена　'+r.backup)
 }
 $('#exit').onclick=async()=>{await remember();stop();current=null;leave();await flush();await api('shutdown');dlg.close();document.body.innerHTML='<main><h1>Работа завершена</h1><p>Можно закрыть эту вкладку.</p></main>'}
}
course=await api('course')
showLearner()
$('#learner').onclick=()=>profileForm(false)
if(!course.profile?.name)await profileForm(true)
let lastInput=Date.now(),tick=Date.now()
for(const event of ['pointerdown','keydown','scroll','input','pointermove'])window.addEventListener(event,()=>lastInput=Date.now(),{passive:true})
if(course.pilot){
  $('header .brand').title='Включён локальный журнал пилотного прохождения'
  setInterval(()=>{
    let now=Date.now(),duration=(now-tick)/1000;tick=now
    if(!document.hidden&&current&&!current.demo&&!busy&&now-lastInput<60000)
       call('activity',{action:'active',duration:Math.min(duration,10)})
  },10000)
}
await navigate()


function showLearner(){
 const p=course.profile||{},el=$('#learner')
 el.textContent=p.name||'';el.hidden=!p.name
}
// The first start asks for a name; the e-mail is optional. Both stay on this computer.
function profileForm(first){
 const p=course.profile||{}
 return new Promise(done=>{
   dlg.innerHTML=`<form id="profileForm" class="profile"><h2>${first?'Знакомство':'Профиль'}</h2>
   <p>${first?'Представьтесь, чтобы курс подписывал ваш отчёт. ':''}Имя и почта хранятся только на этом компьютере и попадают в отчёт и служебный журнал.</p>
   <label>Имя<input id="learnerName" required maxlength="80" autocomplete="name" value="${esc(p.name||'')}"></label>
   <label>Электронная почта · необязательно<input id="learnerEmail" type="email" maxlength="120" autocomplete="email" value="${esc(p.email||'')}"></label>
   <p id="profileError" class="feedback bad" role="status" hidden></p>
   <div class="row"><button class="primary">${first?'Начать':'Сохранить'}</button>${first?'':'<button type="button" id="profileCancel">Отмена</button>'}</div></form>`
   dlg.oncancel=e=>{if(first)e.preventDefault()}
   if(!first)$('#profileCancel').onclick=()=>{dlg.close();done()}
   $('#profileForm').onsubmit=async e=>{
     e.preventDefault()
     try{
       const r=await api('profile',{name:$('#learnerName').value,email:$('#learnerEmail').value})
       course.profile=r.profile;showLearner();dlg.oncancel=null;dlg.close();done()
     }catch(err){$('#profileError').textContent=err.message;$('#profileError').hidden=false}
   }
   if(!dlg.open)dlg.showModal()
   $('#learnerName').focus()
 })
}
async function predict(c){
 stop()
 let base=c.scene,controls=c.unit.controls
 const panel=$('#forecast')
 const n=c.challenge=(c.challenge||0)+1
 const metrics=Object.keys(base.metrics).filter(k=>Number.isFinite(base.metrics[k]))
 const keys=all('#knobs label:not([hidden]) [data-key]').map(el=>el.dataset.key)
 const state=structuredClone(base.state)
 const maxStep=base.stepLimit??c.unit.steps
 if(!keys.length&&!maxStep){
   panel.innerHTML='<p class="muted">Нет доступных настроек или шагов для прогноза.</p>'
   return toast('Нет доступных настроек или шагов для прогноза.')
 }
 if(!metrics.length)return toast('Выберите исходные настройки интерактива.')
 let promptText
 if(keys.length){
   let pick=(n+c.attempt.seed)%keys.length,key=keys[pick],spec=controls[key],x=state.params[key]
   const isMenu=spec.length===3
   let vals=isMenu?spec[2].map((s,i)=>i):[spec[2],spec[3],spec[1]]
   const others=vals.filter(v=>v!==x)
   if(!others.length)return
   const v=state.params[key]=others[n%others.length]
   const display=z=>isMenu?esc(spec[2][z]):num(z)
   promptText=`Изменим только «${esc(spec[0])}» с ${display(x)} на ${display(v)}.`
 }else{
   const nextT=state.t<maxStep?state.t+1:0
   state.t=nextT
   if(c.unit.sweep){
     const sp=controls[c.unit.sweep],pos=c.unit.descending?c.unit.steps-nextT:nextT
     state.params[c.unit.sweep]=+(sp[2]+pos*sp[4]).toFixed(9)
   }
   if(base.sweepValues)state.params[base.sweepValues.key]=base.sweepValues.values[Math.min(nextT,base.sweepValues.values.length-1)]
   promptText=`Перейдём с шага ${base.state.t} на шаг ${nextT}.`
 }
 panel.innerHTML='<p>Вычисляем результат…</p>'
 const future=await call('scene',{state},c)
 if(!panel.isConnected||n!==c.challenge)return
 const usable=metrics.filter(k=>Number.isFinite(future.metrics[k]))
 const changes=usable.filter(k=>num(base.metrics[k])!==num(future.metrics[k]))
 const pool=(changes.length&&n%4!==0)?changes:usable
 if(!pool.length){panel.textContent='Измените настройки и попробуйте ещё раз.';return}
 const name=pool[n%pool.length],before=base.metrics[name],after=future.metrics[name]
 const options=['Уменьшится','Сохранится','Увеличится']
 const good=num(before)===num(after)?1:after>before?2:0
 panel.innerHTML=`<div class="note"><p>${promptText} Как изменится «${esc(name)}» относительно ${num(before)} при точности панели?</p>
 <div class="row">${options.map((v,i)=>`<button data-v="${i}">${v}</button>`).join('')}</div><div id="judgement"></div></div>`
 panel.querySelectorAll('button').forEach(el=>el.onclick=()=>{
    if(base!==c.scene)return toast('Условия изменились. Запросите новый прогноз.')
    panel.querySelectorAll('button').forEach(btn=>btn.disabled=true)
    const right=+el.dataset.v===good
    if(!c.demo&&course.pilot)call('activity',{action:'prediction'})
    $('#judgement').innerHTML=`<p><b>${right?'Верно.':'Сверьте с расчётом.'}</b> ${options[good]} при данных условиях. Было ${num(before)}, стало ${num(after)}.</p><button id="compareNow">Показать изменение</button>`
    $('#compareNow').onclick=()=>{
      stop();clearTimeout(sceneTimer);sceneAbort?.abort();sceneAbort=null;serial++
      c.undo.push(c.state);c.pins.unshift({state:base.state,label:'До прогноза',metrics:base.metrics})
      pins(c);showResult(c,future);$('#compareNow').disabled=true
    }
 })
}


function applied(){
 const methods={const:'Постоянный класс',tree:'Дерево',forest:'Лес · 60 деревьев',knn:'5 соседей',logit:'Логистическая регрессия',lda:'LDA · автоматическое сжатие',qda:'QDA · добавка 0,2'}
 const opts=d=>Object.entries(d).map(([v,t])=>`<option value="${v}">${esc(t)}</option>`).join('')
 root.innerHTML=`<div class="wrap"><h1>Инженерные задачи</h1><p>Сравнивайте модели на одних и тех же контрольных блоках. Таблица результатов сохраняется до выхода из раздела.</p>
 <div class="panel"><div class="knobs"><label>Данные<select id="dataset">${opts(Object.fromEntries(Object.entries(course.cases).map(([k,a])=>[k,a[0]])))}</select></label>
 <label>Модель<select id="estimator">${opts(methods)}</select></label>
 <label id="splitGroup">Разбиение<select id="split"><option value="random">Случайное</option><option value="group">Группы одинаковых измерений</option><option value="time">По порядку наблюдений</option></select></label>
 <label id="depthGroup">Макс. глубина<input type="number" id="depth" min="1" max="10" value="5"></label>
 <label id="cutoffGroup">Порог тревоги<input id="cutoff" type="number" value="0.5" min="0" max="1" step="0.05"></label>
 <label id="penaltyGroup">Цена пропуска<input id="penalty" type="number" value="8" min="1" max="100" step="1"></label></div>
 <div id="caseInfo"></div><div class="row"><button id="estimate" class="primary">Проверить на пяти блоках</button><button id="caseSave" disabled>Скачать сравнение</button></div>
 <p class="muted" id="caseJob"></p></div><div id="caseHistory"></div><div id="caseResult"></div></div>`
 const history=[]
 const draw=()=>{
    const k=$('#dataset').value,[title,links,question]=course.cases[k]
    $('#splitGroup').hidden=!k.startsWith('robot')
    $('#depthGroup').hidden=$('#estimator').value!=='tree'
    $('#cutoffGroup').hidden=$('#penaltyGroup').hidden=k!=='ai4i'
    $('#caseInfo').innerHTML=`<p>${esc(question)}</p><p class="row">Связанные занятия　${links.split(' ').map(id=>`<a href="#lesson/${id}">${id}</a>`).join('')}</p>`
 }
 $('#dataset').onchange=$('#estimator').onchange=draw;draw()
 $('#caseSave').onclick=()=>download('MLCourse-сравнение.json',JSON.stringify(history,null,2))
 $('#estimate').onclick=async()=>{
    const name=$('#dataset').value,kind=$('#estimator').value,split=name.startsWith('robot')?$('#split').value:'random'
    const numbers=all('.knobs label:not([hidden]) input')
    if(!numbers.every(el=>el.value&&el.reportValidity()))return toast('Проверьте параметры.')
    const args={name,kind,split,depth:+$('#depth').value,threshold:+$('#cutoff').value,cost:+$('#penalty').value}
    const currentJob=$('#caseJob'),button=$('#estimate')
    button.disabled=true;currentJob.textContent='Обучаем пять моделей на CPU…'
    try{
       const r=await api('case',args)
       if(!currentJob.isConnected)return
       const title=course.cases[name][0],desc=methods[kind]+(kind==='tree'?' · '+args.depth:'')
       const source=course.sources[r.source]
       currentJob.textContent='Готово. Для следующего сравнения измените один параметр.'
       history.unshift({args,r,title,desc})
       $('#caseSave').disabled=false
       $('#caseHistory').innerHTML=`<div class="panel"><h2>Сравнение</h2>${table(['Набор','Модель','Разбиение','Порог','Обучение','Контроль','F1 макро','Цена'],history.map(({args:a,r:z,title,desc})=>[title,desc,{random:'Стратификация',group:'Группы',time:'Порядок'}[a.split],a.name==='ai4i'?a.threshold:'—',z.metrics['Обучение'],z.metrics['Контроль'],z.metrics['Macro-F1'],z.metrics['Стоимость']??'—']))}</div>`
       $('#caseResult').innerHTML=`<div class="panel"><h2>${title} · ${desc}</h2>${r.lowRank?'<p class="warn">В одном или нескольких классах недостаточно независимых наблюдений для оценки полной ковариации. Сравните с LDA и проверьте устойчивость QDA.</p>':''}<p>Среднее по пяти блокам. ${{random:'Стратификация с перемешиванием, random_state=42.',group:'Одинаковые векторы признаков остаются в одном блоке.',time:'Обучаемся на прошлом и проверяем на следующих строках.'}[split]} Стандартизация для kNN, логистической модели и дискриминантного анализа оценивается на обучающей части каждого блока.</p>
       <div class="metrics">${Object.entries(r.metrics).map(([k,v])=>`<div><small>${esc(k)}</small><strong>${num(v)}</strong></div>`).join('')}</div>
       ${table(['Блок','В обучении','В контроле','Accuracy обучения','Accuracy контроля','F1 макро'],r.rows)}
       <h3>Матрица ошибок · только контроль</h3>${charts({matrix:r.matrix,matrixLabels:r.classes},false,'')}
       ${r.rules?`<details><summary>Первые уровни дерева из блока 1</summary><pre class="script">${esc(r.rules)}</pre></details>`:''}
       <p>Если для класса нет верных положительных ответов, вклад в F1 здесь равен нулю. Повторный выбор настроек по этим блокам требует дополнительной независимой проверки.</p>
       <a href="${source.url}" target="_blank" rel="noopener">${esc(source.title)}</a> · ${esc(source.license)}</div>`
    }finally{button.disabled=false}
 }
}


function bonus(c,q){
 let controls=''
 if(q.options)controls=`<div class="stack">${q.options.map((v,i)=>`<label><input name="variant" value="${i}" type="radio"> ${esc(v)}</label>`).join('')}</div>`
 if(q.count)controls=`<div class="bonusFields" style="grid-template-columns:repeat(${q.cols},1fr)">${Array.from({length:q.count},(_,i)=>`<input aria-label="Ячейка ${i+1}">`).join('')}</div>`
 const host=q.live&&$('#liveBonus')?$('#liveBonus'):$('#tasks')
 const heading=q.live?'Задание к интерактиву':'Дополнительная задача'
 host.insertAdjacentHTML('beforeend',`<div class="note" id="bonus"><div class="row spread"><strong>${heading}</strong><span id="bonusDone" class="bonusDone" hidden>Выполнено ✓</span></div><p style="white-space:pre-line">${esc(q.prompt)}</p>${controls}
 <button id="tryBonus">${q.live?'Проверить настройки':'Сверить решение'}</button><p id="bonusResult" role="status"></p></div>`)
 $('#tryBonus').onclick=async()=>{
    const values=all(q.options?'#bonus input:checked':'#bonus input').map(x=>x.value)
    const result=await call('transfer',{values,state:c.state})
    const target=$('#bonusResult')
    target.textContent=(result.correct?'Верно. ':'Пока не получилось. ')+result.why
    target.className=result.correct?'feedback':'feedback bad'
    if($('#bonusDone'))$('#bonusDone').hidden=!result.correct
 }
}


// The URL identifies the route. Drafts and reading positions belong to this tab.
function itinerary(c){
 const k=c.unit.id,part=k.split('.')[0],slug=c.hash.split('/')[2]
 const pair=Object.entries(course.routes)[Number(slug)],custom=pair?.[1].split(' ').includes(k)
 const list=custom?pair[1].split(' ').map(unit):c.unit.route==='core'?core():group(part)
 const at=list.findIndex(i=>i.id===k),to=id=>'#'+(c.demo?'demo':'lesson')+'/'+id+(custom?'/'+slug:'')
 const title=c.demo?'Демонстрация':custom?pair[0]:c.unit.route==='core'?'Основной курс':part==='P'?'Лабораторные работы':part==='X'?'Углубление':'Дополнение '+part
 return {list,at,part,custom,title,to}
}
function directions(c){
 const {list,at,title,to,custom,part}=itinerary(c)
 const link=(dir,id,label)=>{
   const u=list[at+dir],caption=u?label+' занятие · '+u.id+' '+u.title:''
   if(!u)return dir<0?'':`<a id="lessonNext" class="btn primary" href="${c.demo?'#demo':part==='P'&&!custom?'#labs':'#home'}">К списку ↑</a>`
   return `<a id="${id}" class="btn ${dir>0?'primary':''}" aria-label="${esc(caption)}" title="${esc(caption)}" href="${to(u.id)}">${dir<0?'← Назад':''}<span>${u.id}</span>${dir>0?'Далее →':''}</a>`
 }
 const place=c.demo?title:part==='X'||part==='P'||custom?title:'Лекция '+part
 return `<div class="journey noprint" role="navigation" aria-label="Навигация по занятиям">
 <button id="contents" aria-haspopup="dialog">☰ Содержание</button>
 <button id="topLesson" title="К заголовку занятия"><strong>${esc(place)}</strong><span>${at+1} из ${list.length}</span><b>${c.unit.id}</b></button>
 <div class="switch" role="group" aria-label="Часть занятия">${pagesOf(c).map(([k,name])=>`<button data-tab="${k}" aria-pressed="false">${name}</button>`).join('')}</div>
 ${link(-1,'lessonPrev','Предыдущее')}${link(1,'lessonNext','Следующее')}</div>`
}
function rail(c){
 const {list,at,title,to,custom,part}=itinerary(c),section=custom?list:group(part)
 const n=section.filter(u=>course.progress[u.id]===3).length
 const name=custom?title:part==='X'||part==='P'?title:'Лекция '+part
 return `<div class="sidehead"><b>${esc(name)}</b> <small>${n} / ${section.length}</small></div>${pct(n,section.length)}
 <div class="outline">${section.map(u=>`<a href="${to(u.id)}" ${u.id===list[at].id?'aria-current="page"':''}><b>${course.progress[u.id]===3?'✓ ':''}${u.id}</b>${esc(u.title)}</a>`).join('')}</div>
 <div class="sidelinks">${custom?`<a href="#lesson/${c.unit.id}">Выйти из маршрута</a>`:''}<a href="#help">Словарь и источники</a><a href="#home">Все лекции</a></div>`
}
function alignRail(){
 const a=$('.outline [aria-current]'),box=$('.outline')
 if(a&&box)box.scrollTop=a.offsetTop-18
}
function contents(c){
 const {list,to,part,custom,title}=itinerary(c),mode=c.demo?'demo':'lesson'
 const sections=[...new Set(course.units.map(u=>u.id.split('.')[0]))]
 modal('Содержание курса',`<input type="search" id="findLesson" placeholder="Тема, занятие или слайд 07/24" aria-label="Поиск занятия">
 <div class="row spread compact"><a href="#${c.demo?'demo':'home'}">${c.demo?'Все демонстрации':'Программа курса'}</a>${custom?`<a href="#${mode}/${c.unit.id}">Выйти из маршрута</a>`:''}<a href="#help">Справочник</a></div><div id="found"></div>`)
 const input=$('#findLesson')
 input.oninput=()=>{
    const q=input.value.toLowerCase().trim()
    const html=(items,name,open,route=false)=>{
      const matches=items.filter(u=>[u.id,u.title,u.lead,name,...(course.detailTitles[u.id]||[])].join(' ').toLowerCase().includes(q))
      if(!matches.length)return ''
      return `<details class="chapter" ${open||q?'open':''}><summary>${esc(name)} · ${matches.length}</summary>${matches.map(u=>line(u,mode,route?to(u.id):null,true)).join('')}</details>`
    }
    const pos=q.match(/^(\d{1,2})\s*\/\s*(\d*)$/)
    const deck=pos?.[1].padStart(2,'0')
    const hits=q?Object.entries(course.slides).filter(([page,[,topic]])=>pos?
       page.startsWith(deck+'/')&&(!pos[2]||Number(page.split('/')[1])===Number(pos[2])):
       q.length>=3&&topic.toLowerCase().includes(q)):[]
    const pages=hits.length?`<details class="chapter" ${pos?'open':''}><summary>Слайды · ${hits.length}</summary>${hits.map(([page,[study,topic,shown,owner]])=>{
       const u=unit(study==='-'?owner:study)
       const tags=[shown?'':'скрытый',study==='-'?'без отдельного разбора':'',u.route==='extra'?'дополнение':''].filter(Boolean)
       return `<a class="item" href="#${mode}/${u.id}"><span class="num">${page}</span><span>${esc(topic)}<br><small>${esc(u.title)}${tags.length?' · '+tags.join(' · '):''}</small></span><b>${u.id}</b></a>`
    }).join('')}</details>`:''
    $('#found').innerHTML=((custom&&!q?html(list,title,true,true):'')+sections.map(s=>html(group(s),s+' · '+group(s)[0].module,!custom&&s===part)).join('')+pages)||'<p>Совпадений нет.</p>'
    all('#found a').forEach(a=>a.onclick=()=>{
       if(!c.demo&&a.hash!==c.hash&&unit(a.hash.split('/')[1]).route!==c.unit.route)backlinks.set(a.hash,c.hash)
       dlg.close()
    })
 }
 input.oninput();input.focus()
}
function capture(c){
 if(c?.demo||!c?.state||c!==current)return
 const answers=Object.fromEntries(all('#tasks input[id^=answer]').map(el=>[el.id,el.value]))
 views.set(c.attempt.id,{positions:c.positions,picks:all('#tasks input[type=radio]:checked').map(el=>[el.name,el.value]),illustration:$('.mathExplore input')?.value,answers,tab,y:scrollY,job:c.job,open:all('.reading details').map(d=>d.open)})
}
function resumeView(c){
 if(c.demo)return
 const v=views.get(c.attempt.id)
 lastRead=c.hash
 if(!v)return
 for(const [id,value] of Object.entries(v.answers))if($('#'+id))$('#'+id).value=value
 c.positions=v.positions
 for(const [name,value] of v.picks){const el=all('#tasks input[type=radio]').find(el=>el.name===name&&el.value===value);if(el)el.checked=true}
 if(v.job&&$('#codeStatus')){c.job=v.job;$('#codeStatus').textContent='Для проверки доступен предыдущий запуск.'}
 if(restoreReading){
   goTab(v.tab)
   const slider=$('.mathExplore input')
   if(slider&&v.illustration!==undefined){slider.value=v.illustration;slider.oninput()}
   all('.reading details').forEach((el,i)=>el.open=!!v.open[i])
   document.fonts.ready.then(()=>{if(c===current)window.scrollTo(0,v.y)})
 }
}
