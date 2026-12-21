// Small, self-contained numerical illustrations in the text of the lessons.
// All x coordinates and y values use the scales described in the accompanying question.
import {esc,color} from './plots.js'
import {compileExpr,resolveSpec,formatRead} from './reading.js'

const fmt=v=>Math.abs(v)<1e-10?'0':String(+v.toFixed(4)).replace('.',',')

const FALLBACK={
 '01.06':{prompt:'В двух блоках постоянны доли ошибок 1/2 и 1/8. Измените долю объектов первого блока.',axis:'Доля первого блока',range:[.05,.95,.05,.2],lines:[{name:'По объектам',expr:'0.5*x+0.125*(1-x)'},{name:'По блокам',expr:'5/16'}],read:{cases:[{when:'abs(x-0.5)<1e-9',text:'Оба блока одинакового размера.'}],else:'Разность средних равна {0.375*(x-0.5)}.'}},
 '02.07':{prompt:'Перемещайте запрос от второго измерения к краю окна. Сравните точный ответ с прямой через концы участка.',axis:'Координата запроса x',range:[1,2,.01,1.5],lines:[{name:'Среднее',expr:'(3-x)/(5-2*x)'},{name:'Прямая',expr:'(1+x)/3'}],read:'Веса равны {1-x/2} и {(3-x)/2}. Наклон средней кривой равен {1/(5-2*x)^2}.'},
 '03.07':{prompt:'При R = 2, γ = 0,5 и единичном шаге сравните нижнюю границу проекции с верхней границей нормы.',axis:'Количество исправлений T',range:[0,24,1,16],lines:[{name:'Проекция ≥',expr:'0.5*x'},{name:'Норма ≤',expr:'2*sqrt(x)'}],read:{cases:[{when:'x>16',text:'Противоречие. Проекция не может превышать норму.'},{when:'abs(x-16)<1e-9',text:'Границы встретились. Следующее исправление уже невозможно.'}],else:'Условия допускают столько исправлений. Это не прогноз их числа.'}},
 '04.03':{prompt:'У двух совпавших точек метки противоположны. Двигайте смещение b и проследите за суммой штрафов.',axis:'Смещение b',range:[-2,2,.05,0],lines:[{name:'Сумма hinge',expr:'max(0,1-x)+max(0,1+x)'}],read:{parts:[{text:'Вклады {max(0,1-x)} и {max(0,1+x)}.'},{cases:[{when:'abs(x)<=1',text:'Минимум достигнут.'}],else:'Одна потеря уже не может уменьшаться.'}]}},
 '05.06':{prompt:'Доли единиц внутри ветвей равны 1 и 1/3. Меняйте долю объектов, направляемых влево.',axis:'Доля левой ветви q',range:[.01,.99,.01,.25],lines:[{name:'Выигрыш Джини',expr:'8*x*(1-x)/9'},{name:'Удвоенный',expr:'16*x*(1-x)/9'}],read:'Доля единиц в родителе {x+(1-x)/3}. Максимум обеих кривых при равных размерах ветвей.'},
 '06.09':{prompt:'Для спектра 1 и 0,001 добавьте одинаковое τ ко всем собственным значениям. Смотрите на быстрое изменение около нуля.',axis:'Добавка τ',range:[0,.04,.0005,.01],lines:[{name:'Число обусловленности',expr:'(1+x)/(0.001+x)'}],read:'Наибольший множитель в обратной матрице {1/(0.001+x)}.'},
 '07.05':{prompt:'Основание равнобедренного треугольника равно 2. Сначала объединяем концы основания. Сравните высоты второго слияния.',axis:'Высота треугольника h',range:[1.74,2.5,.01,1.9],lines:[{name:'Центры',expr:'x'},{name:'Уорд',expr:'sqrt(4/3)*x'},{name:'Первое слияние',expr:'2'}],read:{cases:[{when:'x<2',text:'У центроидного метода второе слияние ниже первого.'}],else:'Инверсии уже нет.'}},
 '08.03':{prompt:'Меняйте коэффициент голоса. У правила A верная масса 0,64 и ошибочная 0,16. У B соответственно 0,25 и 0,04.',axis:'Вес α',range:[0,1.65,.001,.693],lines:[{name:'Z для A',expr:'0.64*exp(-x)+0.16*exp(x)+0.2'},{name:'Z для B',expr:'0.25*exp(-x)+0.04*exp(x)+0.71'}],read:'Производная Z для A равна {0.16*exp(x)-0.64*exp(-x)}. При смене знака найдите минимум.'},
 '04.09':{prompt:'Потеря Мешалкина при b = 2. Проследите за силой поправки справа от нуля.',axis:'Остаток u',range:[0,4,.02,1],lines:[{name:'Потеря',expr:'2*(1-exp(-x*x/2))'},{name:'Производная',expr:'2*x*exp(-x*x/2)'}],read:{parts:[{text:'Вторая производная {2*exp(-x*x/2)*(1-x*x)}.'},{cases:[{when:'x>1',text:'Влияние большого остатка убывает.'},{when:'abs(x-1)<1e-9',text:'Здесь поправка максимальна.'}],else:'Поправка ещё растёт.'}]}},
 '11.10':{idx:1,prompt:'Старое состояние 0,6, кандидат −0,2. Сравните трактовки одного числа на входе вентиля.',axis:'Значение вентиля',range:[0,1,.01,.25],lines:[{name:'Доля нового z′',expr:'0.6-0.8*x'},{name:'Доля прошлого z',expr:'-0.2+0.8*x'}],read:'При доле нового {x} в основном эксперименте нужна доля прошлого {1-x}.'}
}

function graph(spec,x,fns){
 const {range:[lo,hi],lines}=spec,params=spec.params||null
 const samples=Array.from({length:121},(_,i)=>lo+(hi-lo)*i/120)
 const values=fns.flatMap(f=>samples.map(v=>f(v,params)))
 const min=Math.min(...values),max=Math.max(...values)
 const X=v=>62+304*(v-lo)/(hi-lo),Y=y=>151-127*(y-min)/(max-min||1)
 const tick=v=>(Math.abs(v)>=1e6||Math.abs(v)>0&&Math.abs(v)<1e-3)?v.toExponential(1).replace('.',','):new Intl.NumberFormat('ru-RU',{maximumSignificantDigits:4,useGrouping:false}).format(v)
 const label=(a,b,s,align='middle')=>`<text x="${a}" y="${b}" font-size="11" text-anchor="${align}" fill="#425b5f">${esc(s)}</text>`
 const grid=[min,(max+min)/2,max].map(y=>`<path d="M62 ${Y(y)}h304" stroke="#cfddda"/>${label(56,Y(y)+4,tick(y),'end')}`).join('')
 const paths=fns.map((f,i)=>`<polyline points="${samples.map(v=>X(v)+','+Y(f(v,params))).join(' ')}" fill="none" stroke="${color(i)}" stroke-width="2.6" stroke-dasharray="${['none','7 3','2 3'][i%3]}"/>`).join('')
 const dots=fns.map((f,i)=>`<circle cx="${X(x)}" cy="${Y(f(x,params))}" r="4.5" stroke="white" fill="${color(i)}"/>`).join('')
 return `<svg viewBox="0 0 392 182" role="img" aria-label="${esc(spec.axis)}" style="touch-action:none;cursor:ew-resize">${grid}
 ${label(X(lo),171,fmt(lo),'start')}${label(X((hi+lo)/2),171,fmt((hi+lo)/2),'middle')}${label(X(hi),171,fmt(hi),'end')}
 <path stroke="#647781" d="M${X(x)} 14V151"/>${paths}${dots}<circle cx="${X(x)}" cy="151" r="5" fill="#106459" stroke="white" stroke-width="1.8"/></svg>`
}

function snap(val,lo,hi,step){
 const clamped=Math.min(hi,Math.max(lo,val))
 const snapped=lo+Math.round((clamped-lo)/step)*step
 return +Math.min(hi,Math.max(lo,snapped)).toFixed(9)
}

export function illustrate(key,section,idx=0,widgets){
 if(!section)return
 if(typeof idx==='object'&&idx!==null){widgets=idx;idx=0}
 const raw=widgets?.derivations?.[key]??widgets?.[key]??FALLBACK[key]
 if(!raw)return
 let chosen=null
 if(Array.isArray(raw))chosen=raw.find((it,i)=>(it.idx??i)===idx)
 else if((raw.idx??0)===idx)chosen=raw
 if(!chosen)return
 const spec=resolveSpec(chosen,widgets?.templates)
 const [lo,hi,step,x0]=spec.range
 const fns=spec.lines.map(l=>compileExpr(l.expr))
 const params=spec.params||null
 const el=document.createElement('div')
 el.className='mathExplore'
 const poe=spec.poe?`<details class="miniPoe"><summary>Мини-прогноз</summary><div class="note"><p>${esc(spec.poe.question)}</p><div class="row">${spec.poe.options.map((o,i)=>`<button type="button" data-poe="${i}">${esc(o)}</button>`).join('')}</div><p class="poeFeedback"></p></div></details>`:''
 el.innerHTML=`<p>${esc(spec.prompt)}</p><div class="trace"></div>
 <label>${esc(spec.axis)} <b></b><input type="range" min="${lo}" max="${hi}" step="${step}" value="${x0}"></label>
 <output></output><p class="observation"></p>${poe}`
 const target=section.querySelector('.selfcheck')
 if(target)target.before(el)
 else section.append(el)
 const slider=el.querySelector('input'),trace=el.querySelector('.trace')
 slider.oninput=()=>{
   const v=Number(slider.value)
   el.querySelector('b').textContent=fmt(v)
   trace.innerHTML=graph(spec,v,fns)
   el.querySelector('output').innerHTML=spec.lines.map((l,i)=>`<span style="color:${color(i)}">${esc(l.name)}　${fmt(fns[i](v,params))}</span>`).join('')
   el.querySelector('.observation').textContent=formatRead(spec.read,v,fmt,params)
 }
 let dragging=false
 const moveToEvent=e=>{
   const svg=trace.querySelector('svg')
   if(!svg)return
   const ctm=svg.getScreenCTM()
   const ux=ctm?new DOMPoint(e.clientX,e.clientY).matrixTransform(ctm.inverse()).x:(e.clientX-svg.getBoundingClientRect().left)/Math.max(1,svg.getBoundingClientRect().width)*392
   const val=snap(lo+(hi-lo)*Math.min(1,Math.max(0,(ux-62)/304)),lo,hi,step)
   if(Number(slider.value)!==val){slider.value=val;slider.oninput()}
 }
 trace.onpointerdown=e=>{
   if(!e.target.closest('svg'))return
   dragging=true
   trace.setPointerCapture?.(e.pointerId)
   moveToEvent(e)
 }
 trace.onpointermove=e=>{if(dragging)moveToEvent(e)}
 trace.onpointerup=trace.onpointercancel=()=>{dragging=false}
 if(spec.poe){
   const box=el.querySelector('.miniPoe')
   box?.querySelectorAll('button[data-poe]').forEach(btn=>btn.onclick=()=>{
     box.querySelectorAll('button[data-poe]').forEach(b=>b.disabled=true)
     const ok=Number(btn.dataset.poe)===spec.poe.correct
     const fb=box.querySelector('.poeFeedback')
     fb.className='poeFeedback feedback'+(ok?'':' bad')
     fb.textContent=(ok?'Верно. ':'Проверьте на графике. ')+spec.poe.why
   })
 }
 slider.oninput()
}
