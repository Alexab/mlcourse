// Small, self-contained numerical illustrations in the text of the lessons.
// All x coordinates and y values use the scales described in the accompanying question.
import {esc,color} from './plots.js'

const fmt=v=>Math.abs(v)<1e-10?'0':String(+v.toFixed(4)).replace('.',',')
const examples={
 '01.06':{
  prompt:'В двух блоках постоянны доли ошибок 1/2 и 1/8. Измените долю объектов первого блока.',
  axis:'Доля первого блока',range:[.05,.95,.05,.2],
  lines:[['По объектам',x=>.5*x+.125*(1-x)],['По блокам',()=>5/16]],
  read:x=>x===.5?'Оба блока одинакового размера.':'Разность средних равна '+fmt(.375*(x-.5))+'.'
 },
 '02.07':{
  prompt:'Перемещайте запрос от второго измерения к краю окна. Сравните точный ответ с прямой через концы участка.',
  axis:'Координата запроса x',range:[1,2,.01,1.5],
  lines:[['Среднее',(x)=>(3-x)/(5-2*x)],['Прямая',x=>(1+x)/3]],
  read:x=>'Веса равны '+fmt(1-x/2)+' и '+fmt((3-x)/2)+'. Наклон средней кривой равен '+fmt(1/(5-2*x)**2)+'.'
 },
 '03.07':{
  prompt:'При R = 2, γ = 0,5 и единичном шаге сравните нижнюю границу проекции с верхней границей нормы.',
  axis:'Количество исправлений T',range:[0,24,1,16],
  lines:[['Проекция ≥',t=>.5*t],['Норма ≤',t=>2*Math.sqrt(t)]],
  read:t=>t>16?'Противоречие. Проекция не может превышать норму.':t===16?'Границы встретились. Следующее исправление уже невозможно.':'Условия допускают столько исправлений. Это не прогноз их числа.'
 },
 '04.03':{
  prompt:'У двух совпавших точек метки противоположны. Двигайте смещение b и проследите за суммой штрафов.',
  axis:'Смещение b',range:[-2,2,.05,0],
  lines:[['Сумма hinge',b=>Math.max(0,1-b)+Math.max(0,1+b)]],
  read:b=>'Вклады '+fmt(Math.max(0,1-b))+' и '+fmt(Math.max(0,1+b))+'. '+(Math.abs(b)<=1?'Минимум достигнут.':'Одна потеря уже не может уменьшаться.')
 },
 '05.06':{
  prompt:'Доли единиц внутри ветвей равны 1 и 1/3. Меняйте долю объектов, направляемых влево.',
  axis:'Доля левой ветви q',range:[.01,.99,.01,.25],
  lines:[['Выигрыш Джини',q=>8*q*(1-q)/9],['Удвоенный',q=>16*q*(1-q)/9]],
  read:q=>'Доля единиц в родителе '+fmt(q+(1-q)/3)+'. Максимум обеих кривых при равных размерах ветвей.'
 },
 '06.09':{
  prompt:'Для спектра 1 и 0,001 добавьте одинаковое τ ко всем собственным значениям. Смотрите на быстрое изменение около нуля.',
  axis:'Добавка τ',range:[0,.04,.0005,.01],
  lines:[['Число обусловленности',t=>(1+t)/(.001+t)]],
  read:t=>'Наибольший множитель в обратной матрице '+fmt(1/(.001+t))+'.'
 },
 '07.04':{
  prompt:'Основание равнобедренного треугольника равно 2. Сначала объединяем концы основания. Сравните высоты второго слияния.',
  axis:'Высота треугольника h',range:[1.74,2.5,.01,1.9],
  lines:[['Центры',h=>h],['Уорд',h=>Math.sqrt(4/3)*h],['Первое слияние',()=>2]],
  read:h=>h<2?'У центроидного метода второе слияние ниже первого.':'Инверсии уже нет.'
 },
 '08.02':{
  prompt:'Меняйте коэффициент голоса. У правила A верная масса 0,64 и ошибочная 0,16. У B соответственно 0,25 и 0,04.',
  axis:'Вес α',range:[0,1.65,.001,.693],
  lines:[['Z для A',a=>.64*Math.exp(-a)+.16*Math.exp(a)+.2],['Z для B',a=>.25*Math.exp(-a)+.04*Math.exp(a)+.71]],
  read:a=>'Производная Z для A равна '+fmt(.16*Math.exp(a)-.64*Math.exp(-a))+'. При смене знака найдите минимум.'
 },
 '04.09':{
  prompt:'Потеря Мешалкина при b = 2. Проследите за силой поправки справа от нуля.',
  axis:'Остаток u',range:[0,4,.02,1],
  lines:[['Потеря',u=>2*(1-Math.exp(-u*u/2))],['Производная',u=>2*u*Math.exp(-u*u/2)]],
  read:u=>'Вторая производная '+fmt(2*Math.exp(-u*u/2)*(1-u*u))+'. '+(u>1?'Влияние большого остатка убывает.':u===1?'Здесь поправка максимальна.':'Поправка ещё растёт.')
 },
 '11.10':{
  prompt:'Старое состояние 0,6, кандидат −0,2. Сравните трактовки одного числа на входе вентиля.',
  axis:'Значение вентиля',range:[0,1,.01,.25],
  lines:[['Состояние при доле нового z′',z=>.6-.8*z],['Состояние при доле прошлого z',z=>-.2+.8*z]],
  read:z=>'При доле нового '+fmt(z)+' в основном эксперименте нужна доля прошлого '+fmt(1-z)+'.'
 }
}

function graph(example,x){
 const {range:[lo,hi],lines}=example
 const samples=Array.from({length:121},(_,i)=>lo+(hi-lo)*i/120)
 const values=lines.flatMap(([,f])=>samples.map(f))
 const min=Math.min(...values),max=Math.max(...values)
 const X=v=>49+324*(v-lo)/(hi-lo),Y=y=>151-127*(y-min)/(max-min||1)
 const tick=v=>new Intl.NumberFormat('ru-RU',{maximumSignificantDigits:4,useGrouping:false}).format(v)
 const label=(a,b,s,align='middle')=>`<text x="${a}" y="${b}" font-size="12" text-anchor="${align}" fill="#425b5f">${esc(s)}</text>`
 const grid=[min,(max+min)/2,max].map(y=>`<path d="M49 ${Y(y)}h324" stroke="#cfddda"/>${label(44,Y(y)+4,tick(y),'end')}`).join('')
 const paths=lines.map(([,f],i)=>`<polyline points="${samples.map(v=>X(v)+','+Y(f(v))).join(' ')}" fill="none" stroke="${color(i)}" stroke-width="2.6" stroke-dasharray="${['none','7 3','2 3'][i]}"/>`).join('')
 const dots=lines.map(([,f],i)=>`<circle cx="${X(x)}" cy="${Y(f(x))}" r="4.5" stroke="white" fill="${color(i)}"/>`).join('')
 return `<svg viewBox="0 0 392 182" role="img" aria-label="${esc(example.axis)}">${grid}
 ${[lo,(hi+lo)/2,hi].map(v=>label(X(v),171,fmt(v))).join('')}
 <path stroke="#647781" d="M${X(x)} 14V151"/>${paths}${dots}</svg>`
}

export function illustrate(key,section){
 const item=examples[key]
 if(!item||!section)return
 const [lo,hi,step,x]=item.range
 const el=document.createElement('div')
 el.className='mathExplore'
 el.innerHTML=`<p>${esc(item.prompt)}</p><div class="trace"></div>
 <label>${esc(item.axis)} <b></b><input type="range" min="${lo}" max="${hi}" step="${step}" value="${x}"></label>
 <output></output><p class="observation"></p>`
 section.querySelector('.selfcheck').before(el)
 const slider=el.querySelector('input')
 slider.oninput=()=>{
    const v=Number(slider.value)
    el.querySelector('b').textContent=fmt(v)
    el.querySelector('.trace').innerHTML=graph(item,v)
    el.querySelector('output').innerHTML=item.lines.map(([name,f],i)=>`<span style="color:${color(i)}">${esc(name)}　${fmt(f(v))}</span>`).join('')
    el.querySelector('.observation').textContent=item.read(v)
 }
 slider.oninput()
}
