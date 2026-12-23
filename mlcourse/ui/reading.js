// Miniatures have local state. Figures sharing a sync group notify their peers.
import {esc,num} from './plots.js'
import {note} from './journal.js'

const exprCache=new Map()
const FUNCS={
 abs:Math.abs,
 sqrt:v=>Math.sqrt(Math.max(0,v)),
 exp:v=>Math.exp(Math.max(-60,Math.min(60,v))),
 ln:v=>Math.log(Math.max(v,1e-12)),
 log:v=>Math.log(Math.max(v,1e-12)),
 log2:v=>v>0?Math.log2(v):0,
 log10:v=>v>0?Math.log10(v):0,
 sin:Math.sin,cos:Math.cos,tan:Math.tan,tanh:Math.tanh,
 min:Math.min,max:Math.max,
 clip:(v,lo,hi)=>Math.min(hi,Math.max(lo,v)),
 floor:Math.floor,ceil:Math.ceil,round:Math.round,
 sign:v=>v>0?1:v<0?-1:0,
 sigmoid:z=>1/(1+Math.exp(-Math.max(-50,Math.min(50,z)))),
 entropy:p=>p<=0||p>=1?0:-p*Math.log2(p)-(1-p)*Math.log2(1-p),
 hinge:m=>Math.max(0,1-m),
 softplus:z=>z>30?z:Math.log1p(Math.exp(z)),
 if:(c,a,b)=>c?a:b
}
const CONSTS={pi:Math.PI,e:Math.E,ln2:Math.LN2}

function tokenize(src){
 const out=[];let i=0
 while(i<src.length){
   const ch=src[i]
   if(ch<=' '){i++;continue}
   if(ch>='0'&&ch<='9'||(ch==='.'&&src[i+1]>='0'&&src[i+1]<='9')){
     const m=src.slice(i).match(/^(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?/)
     out.push({t:'n',v:Number(m[0])});i+=m[0].length;continue
   }
   if((ch>='a'&&ch<='z')||(ch>='A'&&ch<='Z')||ch==='_'){
     const m=src.slice(i).match(/^[A-Za-z_]\w*/)
     out.push({t:'id',v:m[0]});i+=m[0].length;continue
   }
   const two=src.slice(i,i+2)
   if(['<=','>=','==','!=','**'].includes(two)){out.push({t:'op',v:two});i+=2;continue}
   if('+-*/^()?:,<>=!'.includes(ch)){out.push({t:'op',v:ch});i+=1;continue}
   throw new Error('Unexpected char in expr: '+ch)
 }
 return out
}

export function compileExpr(src){
 if(typeof src==='number')return ()=>src
 const key=String(src)
 if(exprCache.has(key))return exprCache.get(key)
 const toks=tokenize(key);let pos=0
 const peek=()=>toks[pos], next=()=>toks[pos++]
 const match=(t,v)=>{const p=peek();if(p&&p.t===t&&(v===undefined||p.v===v)){pos++;return true}return false}
 function parseTernary(){
   let cond=parseCmp()
   if(match('op','?')){const a=parseTernary();match('op',':');const b=parseTernary();return (x,p)=>cond(x,p)?a(x,p):b(x,p)}
   return cond
 }
 function parseCmp(){
   let left=parseAdd()
   while(peek()?.t==='op'&&['<','<=','>','>=','==','!='].includes(peek().v)){
     const op=next().v,right=parseAdd()
     const prev=left
     left=(x,p)=>{const a=prev(x,p),b=right(x,p);return op==='<'?+(a<b):op==='<='?+(a<=b):op==='>'?+(a>b):op==='>='?+(a>=b):op==='=='?+(a===b):+(a!==b)}
   }
   return left
 }
 function parseAdd(){
   let left=parseMul()
   while(peek()?.t==='op'&&(peek().v==='+'||peek().v==='-')){
     const op=next().v,right=parseMul(),prev=left
     left=op==='+'?(x,p)=>prev(x,p)+right(x,p):(x,p)=>prev(x,p)-right(x,p)
   }
   return left
 }
 function parseMul(){
   let left=parseUnary()
   while(peek()?.t==='op'&&(peek().v==='*'||peek().v==='/')){
     const op=next().v,right=parseUnary(),prev=left
     left=op==='*'?(x,p)=>prev(x,p)*right(x,p):(x,p)=>{const d=right(x,p);return d===0?0:prev(x,p)/d}
   }
   return left
 }
 function parsePow(){
   // Exponentiation binds before a leading sign. The exponent may itself be signed.
   const left=parsePrimary()
   if(peek()?.t==='op'&&(peek().v==='^'||peek().v==='**')){
     next();const right=parseUnary()
     return (x,p)=>Math.pow(left(x,p),right(x,p))
   }
   return left
 }
 function parseUnary(){
   if(match('op','+'))return parseUnary()
   if(match('op','-')){const r=parseUnary();return (x,p)=>-r(x,p)}
   if(match('op','!')){const r=parseUnary();return (x,p)=>r(x,p)?0:1}
   return parsePow()
 }
 function parsePrimary(){
   const tk=peek()
   if(!tk)return ()=>0
   if(tk.t==='n'){next();const v=tk.v;return ()=>v}
   if(match('op','(')){const e=parseTernary();match('op',')');return e}
   if(tk.t==='id'){
     next();const id=tk.v
     if(match('op','(')){
       const args=[];if(!match('op',')')){do{args.push(parseTernary())}while(match('op',','))}
       match('op',')')
       const fn=FUNCS[id]
       if(!fn)throw new Error('Unknown function: '+id)
       return (x,p)=>fn(...args.map(a=>a(x,p)))
     }
     if(id==='x')return x=>x
     if(id in CONSTS){const c=CONSTS[id];return ()=>c}
     return (x,p)=>p&&id in p?Number(p[id]):0
   }
   return ()=>0
 }
 const fn=parseTernary()
 exprCache.set(key,fn)
 return fn
}

export function resolveSpec(raw,templates){
 if(!raw)return null
 let spec=raw
 if(raw.template&&templates?.[raw.template]){
   const tpl=templates[raw.template]
   const merged={...tpl,...raw}
   const params=raw.params||{}
   const sub=v=>{
     if(typeof v==='string')return v.replace(/\{([A-Za-z_]\w*)\}/g,(m,k)=>k in params?String(params[k]):m)
     if(Array.isArray(v))return v.map(sub)
     if(v&&typeof v==='object'){
       const o={};for(const [k,val] of Object.entries(v))o[k]=sub(val);return o
     }
     return v
   }
   spec=sub(merged)
 }
 return spec
}

export function formatRead(readSpec,x,fmtFn,params){
 if(typeof readSpec==='string')return readSpec.replace(/\{([^}]+)\}/g,(_,expr)=>fmtFn(compileExpr(expr)(x,params)))
 if(Array.isArray(readSpec))return readSpec.map(item=>formatRead(item,x,fmtFn,params)).filter(Boolean).join(' ')
 if(readSpec&&typeof readSpec==='object'){
   if(readSpec.parts)return formatRead(readSpec.parts,x,fmtFn,params)
   if(readSpec.cases){
     for(const c of readSpec.cases)if(compileExpr(c.when)(x,params))return formatRead(c.text,x,fmtFn,params)
     return formatRead(readSpec.else??readSpec.text??'',x,fmtFn,params)
   }
   if(readSpec.text)return formatRead(readSpec.text,x,fmtFn,params)
 }
 return ''
}

const FALLBACK={
 residual:{title:'Цена одного промаха',axis:'Остаток',range:[-4,4,.1,2],plot:false,lines:[{name:'Модуль',expr:'abs(x)'},{name:'Квадрат',expr:'x^2'}],note:'При удвоении промаха сравните рост двух цен.'},
 alarms:{title:'От балла к решению',axis:'Порог',range:[0,1,.05,.5],geom:'threshold_bars',scores:[.15,.42,.55,.72,.95],lines:[{name:'0,15',expr:'0.15>=x',color:0},{name:'0,42',expr:'0.42>=x',color:0},{name:'0,55',expr:'0.55>=x',color:0},{name:'0,72',expr:'0.72>=x',color:0},{name:'0,95',expr:'0.95>=x',color:0}],note:'Слева указан балл, справа — решение при заданном пороге. Единица означает тревогу.'},
 votes:{title:'Два голоса против одного',axis:'Расстояние до A',range:[.5,2,.05,1],plot:true,lines:[{name:'Вес A',expr:'1/x'},{name:'Сумма B',expr:'1/2+1/3'}],note:'При расстоянии 1,2 суммы совпадают. Два соседа B остаются на расстояниях 2 и 3.'},
 variance:{title:'Усреднение независимых наблюдений',axis:'Размер пакета',range:[1,32,1,4],plot:true,lines:[{name:'Дисперсия',expr:'4/x'},{name:'Стандартное отклонение',expr:'2/sqrt(x)'}],note:'Для двух равновероятных значений 2 и 6 среднее равно 4 при любом размере пакета.'},
 bernoulli:{title:'Логит и вероятности классов',axis:'Логит',range:[-5,5,.1,0],plot:true,lines:[{name:'P(1)',expr:'sigmoid(x)'},{name:'P(0)',expr:'1-sigmoid(x)'}],note:'Сумма равна единице. У отрицательного и положительного исходов разные потери.'},
 soft:{title:'Конкуренция трёх классов',axis:'Логит первого класса',range:[-4,4,.1,0],plot:true,lines:[{name:'Класс A',expr:'exp(x)/(exp(x)+2)'},{name:'Класс B',expr:'1/(exp(x)+2)'},{name:'Класс C',expr:'1/(exp(x)+2)'}],note:'Два остальных логита равны нулю. Изменение первого влияет на все три доли.'},
 prior:{title:'Один вес и два предпочтения',axis:'Вес',range:[-3,3,.1,1],plot:true,lines:[{name:'Нормальное',expr:'x^2/2'},{name:'Лапласа',expr:'abs(x)'}],note:'Высота линии — штраф, то есть минус логарифм плотности без константы. Масштабы равны единице. Сравните рост штрафа около нуля и на концах.'},
 entropy:{title:'Неопределённость двоичного ответа',axis:'Доля класса B',range:[0,1,.01,.25],plot:true,sync:'entropy_split',lines:[{name:'Биты',expr:'entropy(x)'}],note:'Перенесите маркер в точку равновероятных ответов и к краям.'},
 partition:{title:'Вопрос с двумя ветвями',axis:'Доля B слева',range:[0,1,.01,.25],plot:true,sync:'entropy_split',lines:[{name:'Осталось, бит',expr:'entropy(x)'},{name:'Выигрыш, бит',expr:'1-entropy(x)'}],note:'Ветви равны по размеру. Доля B справа равна единице минус доля слева.'},
 correlation:{title:'Разнообразие голосов',axis:'Корреляция двух прогнозов',range:[-1,1,.05,0],plot:true,lines:[{name:'Дисперсия среднего',expr:'(1+x)/2'}],note:'Дисперсия каждого прогноза равна единице. Проверьте два совпадающих прогноза.'},
 bayes:{title:'Доля неисправных приборов среди сработавших',axis:'Доля неисправных',range:[.001,.999,.001,.01],plot:true,lines:[{name:'Верная тревога',expr:'0.9*x'},{name:'Ложная тревога',expr:'0.1*(1-x)'},{name:'Отказ при тревоге',expr:'0.9*x/(0.9*x+0.1*(1-x))'}],note:'Первые две величины — доли верных и ложных тревог среди всех приборов. Третья — доля неисправных среди сработавших.'},
 lda:{title:'Высота плотности в центре',axis:'Стандартное отклонение B',range:[.5,3,.1,1],plot:true,lines:[{name:'Высота A',expr:'1/sqrt(2*pi)'},{name:'Высота B',expr:'1/(x*sqrt(2*pi))'}],note:'По горизонтали меняется разброс B. По вертикали отложено значение плотности в нуле, в общем центре. Стандартное отклонение A равно 1.'},
 kl:{title:'Расхождение прогноза и целевого распределения',axis:'Вероятность модели',range:[.01,.99,.01,.5],plot:true,lines:[{name:'Перекрёстная энтропия',expr:'-0.3*ln(x)-0.7*ln(1-x)'},{name:'KL',expr:'max(0,-0.3*ln(x)-0.7*ln(1-x)-entropy(0.3)*ln2)'}],note:'Целевая доля 0,3. В точке совпадения KL исчезает, а неопределённость цели остаётся. Обе величины в натах.'},
 chain:{title:'Передача градиента',axis:'Выход сигмоиды',range:[.01,.99,.01,.5],plot:true,signed:true,lines:[{name:'По выходу',expr:'x-1'},{name:'По входу',expr:'(x-1)*x*(1-x)'}],note:'Метка 1, потеря равна половине квадрата ошибки. Отрицательные значения идут влево от центра. Сравните две производные в насыщении.'},
 dropout:{title:'За сохранение среднего приходится платить',axis:'Доля отключения',range:[0,.9,.05,.5],plot:true,lines:[{name:'Среднее',expr:'1'},{name:'Выход',expr:'1/(1-x)'},{name:'Дисперсия',expr:'x/(1-x)'}],note:'Для входа 1 показаны среднее, выход активного элемента и дисперсия.'},
 forget:{title:'Затухание единичной записи',axis:'Коэффициент сохранения',range:[0,1,.01,.9],plot:true,lines:[{name:'1 такт',expr:'x'},{name:'5 тактов',expr:'x^5'},{name:'10 тактов',expr:'x^10'}],note:'Новых записей нет. Сравните память после одного, пяти и десяти тактов.'},
 gru:{title:'Два пути в одно состояние',axis:'Сохранение z',range:[0,1,.05,.75],plot:true,signed:true,lines:[{name:'Прошлое',expr:'0.6*x'},{name:'Новое',expr:'-0.2*(1-x)'},{name:'Сумма',expr:'0.8*x-0.2'}],note:'Умножаем прошлое 0,6 на z, а кандидата −0,2 на (1 − z). От нуля в центре положительный вклад идёт вправо, отрицательный влево.'},
 projection:{title:'Поворот оси проекции',axis:'Угол, °',range:[-90,90,1,0],geom:'projection',data:[[-3,-2],[-2,-1],[-1,-1],[0,1],[1,0],[2,1],[3,2]],note:'Отрезки соединяют оранжевые точки с зелёными проекциями. Совместите линию с длинной осью облака.'},
 noise:{title:'Отклонения десяти измерений от сигнала',axis:'Уровень шума σ',range:[0,.6,.05,.3],geom:'noise',z:[0.189053382,-0.522748441,-0.413063543,-2.441467383,1.799707383,1.144165872,-0.325422837,0.773806587,0.28121067,-0.553822836],note:'Пунктир — истинная зависимость y = sin 2πx, точки — 10 измерений. Отрезок от точки до пунктира — шум измерения. Обучение видит только точки и не знает, где проходит пунктир.'},
 clusters:{title:'Две луны, два определения соседства',axis:'Радиус',range:[.05,.75,.01,.24],geom:'clusters',note:'Слева цвет определяется ближайшим центром. Справа соединяем соседей в пределах заданного радиуса и ищем связные группы. Любая точка может продолжать цепочку. Серый цвет показывает изолированные точки.'}
}

let cachedWidgets=null
function getReadingSpec(name,widgets){
 const src=widgets||cachedWidgets
 if(src)cachedWidgets=src
 const raw=src?.reading?.[name]??src?.[name]??FALLBACK[name]
 return resolveSpec(raw,src?.templates)
}

function geometry(spec,x){
 const line=(x1,y1,x2,y2,c='#aec0bd')=>`<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="${c}" stroke-width="1.5"/>`
 const point=(cx,cy,c)=>`<circle cx="${cx}" cy="${cy}" r="4" fill="${c}"/>`
 const g=spec.geom
 let graph='',label='',h=195
 if(g==='noise'){
   const z=spec.z||FALLBACK.noise.z
   const X=u=>60+u*500,Y=v=>100-v*36
   let sq=0,curve=''
   for(let i=0;i<=100;i++)curve+=(i?'L':'M')+X(i/100)+' '+Y(Math.sin(2*Math.PI*i/100))
   graph+='<path d="M60 100H560" stroke="#d3dfdc"/><path d="'+curve+'" fill="none" stroke="#0b7669" stroke-width="2.2" stroke-dasharray="6 4"/>'
   z.forEach((e,i)=>{
     const u=i/9,s=Math.sin(2*Math.PI*u),v=s+x*e
     sq+=(x*e)**2
     graph+=line(X(u),Y(s),X(u),Y(v),'#c74c1d')+point(X(u),Y(v),'#c74c1d')
   })
   label='Средний квадрат шума '+num(sq/z.length)+' при σ = '+num(x)
   return `<svg viewBox="0 0 600 200" role="img" aria-label="${esc(label)}" style="touch-action:none;cursor:ew-resize">${graph}</svg><strong>${esc(label)}</strong>`
 }
 if(g==='projection'){
   h=300
   const v=x*Math.PI/180,u=Math.cos(v),w=Math.sin(v)
   const data=spec.data||FALLBACK.projection.data
   let err=0,variance=0
   graph+=line(300-140*u,150+140*w,300+140*u,150-140*w,'#0b7669')
   for(const [a,b] of data){
     const t=a*u+b*w
     variance+=t*t
     err+=(a-t*u)**2+(b-t*w)**2
     graph+=line(300+a*36,150-b*36,300+t*u*36,150-t*w*36)+point(300+a*36,150-b*36,'#c74c1d')+point(300+t*u*36,150-t*w*36,'#087a69')
   }
   label='Дисперсия проекции '+num(variance/data.length)+' · Средний квадрат расстояния до оси '+num(err/data.length)
   return `<svg viewBox="0 0 600 300" role="img" aria-label="${esc(label)}" style="touch-action:none;cursor:grab">${graph}</svg><strong>${esc(label)}</strong>`
 }
 if(g==='threshold_bars'){
   const scores=spec.scores||[.15,.42,.55,.72,.95]
   const X=v=>48+v*518
   graph='<path stroke="#b6ceca" fill="none" d="M48 64H566"/><path stroke="#6c7475" stroke-dasharray="4" d="M'+X(x)+' 14V68"/>'
   scores.forEach(s=>{
     const on=s>=x
     graph+=`<circle cx="${X(s)}" cy="38" r="7" fill="${on?'#067766':'#94aaa4'}" stroke="#fff" stroke-width="1.5"/>`
     graph+=`<text x="${X(s)}" y="24" font-size="12" text-anchor="middle" fill="#435a59">${num(s)}</text>`
   })
   graph+=`<circle cx="${X(x)}" cy="64" r="6" fill="#106459" stroke="#fff" stroke-width="2"/>`
   graph+=`<g font-size="12" fill="#435a59"><text x="48" y="84">0</text><text x="566" text-anchor="end" y="84">1</text><text x="307" text-anchor="middle" y="84">${esc(spec.axis)}</text></g>`
   return `<svg viewBox="0 0 600 94" role="img" aria-label="${esc(spec.title)}" style="touch-action:none;cursor:ew-resize">${graph}</svg>`
 }
 if(g==='minkowski_ball'){
   const cx=180,cy=105,R=78
   let pts=''
   for(let i=0;i<=120;i++){
     const th=2*Math.PI*i/120,ca=Math.cos(th),sa=Math.sin(th)
     const r=Math.pow(Math.pow(Math.abs(ca),x)+Math.pow(Math.abs(sa),x),-1/x)
     pts+=(i?'L':'M')+(cx+R*r*ca).toFixed(2)+' '+(cy-R*r*sa).toFixed(2)
   }
   graph+=`<path d="M${cx-R-14} ${cy}H${cx+R+14} M${cx} ${cy-R-14}V${cy+R+14}" stroke="#d3dfdc"/>`
   graph+=`<circle cx="${cx}" cy="${cy}" r="${R}" fill="none" stroke="#9eb6b1" stroke-dasharray="4 3"/>`
   graph+=`<path d="${pts}Z" fill="#087a691c" stroke="#087a69" stroke-width="2.4"/>`
   graph+=`<text x="${cx}" y="205" font-size="12" text-anchor="middle" fill="#435a59">Единичная окружность L_${num(x)} (пунктир L₂)</text>`
   const px=340+220*(x-.5)/7.5
   let cpts=''
   for(let i=0;i<=60;i++){
     const pv=.5+7.5*i/60,nv=Math.pow(1+Math.pow(.6,pv),1/pv)
     cpts+=(i?' ':'')+(340+220*i/60)+','+(175-120*(nv-1)/1.56)
   }
   const nv=Math.pow(1+Math.pow(.6,x),1/x)
   graph+=`<path d="M340 24V175H560" stroke="#b6ceca" fill="none"/><polyline points="${cpts}" fill="none" stroke="#c94c1b" stroke-width="2.5"/>`
   graph+=`<path d="M${px} 24V175" stroke="#6c7475" stroke-dasharray="4"/><circle cx="${px}" cy="${175-120*(nv-1)/1.56}" r="5" fill="#c94c1b"/><circle cx="${px}" cy="175" r="6" fill="#106459" stroke="#fff" stroke-width="2"/>`
   graph+=`<text x="450" y="205" font-size="12" text-anchor="middle" fill="#435a59">Норма (1; 0,6) = ${num(nv)}</text>`
   return `<svg viewBox="0 0 600 216" role="img" aria-label="${esc(spec.title)}" style="touch-action:none;cursor:ew-resize">${graph}</svg>`
 }
 const pts=Array.from({length:42},(_,i)=>{const a=(i%21)*Math.PI/20;return i<21?[Math.cos(a),Math.sin(a)]:[1-Math.cos(a),.45-Math.sin(a)]})
 const group=pts.map((_,i)=>i),colors=['#087a69','#cc5523','#455fab','#aa3399']
 const dist=([a,b],[c,d])=>Math.hypot(a-c,b-d)
 for(let i=0;i<42;i++)for(let j=0;j<i;j++)if(dist(pts[i],pts[j])<=x){
   const from=group[i],to=group[j]
   group.forEach((gr,k)=>{if(gr===from)group[k]=to})
 }
 const ids=[...new Set(group)]
 let centres=[[-.5,.5],[1.5,0]],cl
 for(let t=0;t<10;t++){
   cl=pts.map(q=>+(dist(q,centres[1])<dist(q,centres[0])))
   centres=centres.map((_,j)=>{const part=pts.filter((_,i)=>cl[i]===j);return [0,1].map(k=>part.reduce((a,b)=>a+b[k],0)/part.length)})
 }
 graph+=`<circle cx="${410+78*pts[10][0]}" cy="${115-78*pts[10][1]}" r="${78*x}" fill="#087a6912" stroke="#087a69" stroke-dasharray="4 3"/>`
 pts.forEach(([a,b],i)=>{
   graph+=point(110+78*a,115-78*b,colors[cl[i]])+point(410+78*a,115-78*b,ids.length>4?'#829596':colors[ids.indexOf(group[i])])
 })
 label='Число групп слева — 2, справа — '+ids.length+'.'
 return `<svg viewBox="0 0 600 ${h}" role="img" aria-label="${esc(label)}" style="touch-action:none;cursor:ew-resize">${graph}</svg><strong>${esc(label)}</strong>`
}

// One prediction, its retries and (where appropriate) a separate transfer task.
// The first answer remains visible during retries. None of these checks gives credit.
export function miniPrediction(container,spec,answers={},transfer=null){
 if(!spec)return
 const details=document.createElement('details')
 details.className='miniPoe'
 details.innerHTML='<summary>Мини-прогноз</summary><div class="note"></div>'
 container.append(details)
 const host=details.querySelector('.note')
 const unit=location.hash.split('/')[1]
 const index=document.querySelectorAll('.miniPoe').length
 const exercise=(question,followup)=>{
   const card=document.createElement('div')
   card.className=followup?'poeFollowup':'poeMain'
   card.innerHTML=`${followup?'<strong>Другой пример</strong>':''}<p>${esc(question.question)}</p>
   <div class="row">${question.options.map((o,i)=>`<button type="button" data-poe="${i}" aria-pressed="false">${esc(o)}</button>`).join('')}</div>
   <p class="poeFirst"></p><p class="poeFeedback" role="status" tabindex="-1"></p>
   <button type="button" class="poeRetry" hidden>Попробовать ещё раз</button>`
   host.append(card)
   const item='mini'+(followup?100+index:index)
   const state=answers[item]??={first:null,last:null,tries:0}
   const first=card.querySelector('.poeFirst'),feedback=card.querySelector('.poeFeedback')
   const retry=card.querySelector('.poeRetry'),buttons=card.querySelectorAll('[data-poe]')
   function render(){
     const answered=state.last!==null,ok=state.last===question.correct
     if(state.first!==null)first.textContent='Первый ответ — '+question.options[state.first]+(state.first===question.correct?' (верно).':' (ошибка).')
     buttons.forEach((b,i)=>{b.disabled=answered;b.setAttribute('aria-pressed',String(i===state.last))})
     feedback.className='poeFeedback'+(answered?(ok?' feedback':' feedback bad'):'')
     feedback.textContent=!answered?'':ok?'Верно. '+question.why:state.tries===1?'Пока неверно. Проверьте прогноз на иллюстрации и попробуйте ещё раз.':'Пока неверно. '+question.why
     retry.hidden=!answered||ok
     if(ok&&!followup&&transfer)exercise(transfer,true)
   }
   retry.onclick=()=>{
     state.last=null
     render()
     buttons[0].focus({preventScroll:true})
   }
   buttons.forEach((button,i)=>button.onclick=()=>{
     const ok=i===question.correct
     state.first??=i
     state.last=i
     state.tries++
     render()
     const focus=ok?feedback:retry
     focus.focus({preventScroll:true})
     if(!container.closest('.demo'))note('mini',{unit,item,outcome:ok?'correct':'wrong'})
   })
   render()
 }
 exercise(spec,false)
}

// SVG labels are real text. Cancel native selection only for the active drag.
export function bindFigureDrag(host,move){
 let pointer=null
 const end=e=>{
   if(pointer!==e.pointerId)return
   pointer=null
   host.classList.remove('dragging')
   if(host.hasPointerCapture(e.pointerId))host.releasePointerCapture(e.pointerId)
 }
 host.onpointerdown=e=>{
   if(pointer!==null||e.button!==0||!e.target.closest('svg'))return
   e.preventDefault()
   pointer=e.pointerId
   host.classList.add('dragging')
   host.setPointerCapture(pointer)
   move(e)
 }
 host.onpointermove=e=>{
   if(pointer!==e.pointerId)return
   const rect=host.querySelector('svg')?.getBoundingClientRect()
   if(!rect||e.clientX<rect.left||e.clientX>rect.right||e.clientY<rect.top||e.clientY>rect.bottom)return end(e)
   move(e)
 }
 host.onpointerup=host.onpointercancel=host.onlostpointercapture=host.onpointerleave=end
}

function renderBody(name,spec){
 if(!spec)return ''
 const [lo,hi,step,value]=spec.range
 const expand=spec.geom||spec.plot?'<button type="button" class="expand" aria-expanded="false">Крупнее</button>':''
 return `<div class="row spread"><h3>${esc(spec.title)}</h3>${expand}</div><div class="picture"></div><label>${esc(spec.axis)} <output></output><input type="range" min="${lo}" max="${hi}" step="${step}" value="${value}"></label><p>${esc(spec.note)}</p>`
}

export function illustration(name,widgets){
 const spec=getReadingSpec(name,widgets)
 return `<section class="mini" data-figure="${esc(name)}">${renderBody(name,spec)}</section>`
}

function svgPoint(svg,e){
 const ctm=svg.getScreenCTM()
 if(ctm)return new DOMPoint(e.clientX,e.clientY).matrixTransform(ctm.inverse())
 const r=svg.getBoundingClientRect(),vb=svg.viewBox.baseVal
 return {x:(e.clientX-r.left)/Math.max(1,r.width)*vb.width,y:(e.clientY-r.top)/Math.max(1,r.height)*vb.height}
}

function snap(val,lo,hi,step){
 const clamped=Math.min(hi,Math.max(lo,val))
 const snapped=lo+Math.round((clamped-lo)/step)*step
 return +Math.min(hi,Math.max(lo,snapped)).toFixed(9)
}

export function setupFigures(article,widgets,answers){
 if(widgets)cachedWidgets=widgets
 const nodes=[...article.querySelectorAll('.mini')]
 for(const node of nodes){
   const key=node.dataset.figure,spec=getReadingSpec(key,widgets)
   if(!spec)continue
   if(!node.querySelector('input'))node.innerHTML=renderBody(key,spec)
   const input=node.querySelector('input')
   const [lo,hi,step]=spec.range
   const fns=(spec.lines||[]).map(l=>compileExpr(l.expr))
   const params=spec.params||null
   const evalAll=x=>fns.map(fn=>fn(x,params))
   const hasCurvePlot=!!spec.plot&&fns.length>0
   const series=fns.length?Array.from({length:121},(_,i)=>evalAll(lo+(hi-lo)*i/120)):[]
   const peak=Math.ceil(Math.max(1,...series.flat().map(Math.abs))*10-1e-10)/10
   const signed=!!spec.signed
   function paint(){
     const x=+input.value
     node.querySelector('output').value=num(x)
     let view=''
     if(spec.geom){
       view=geometry(spec,x)
     }
     if(hasCurvePlot){
       const minY=signed?-peak:0,maxY=peak
       const scale=v=>160-145*(v-minY)/(maxY-minY||1),xx=48+(x-lo)*518/(hi-lo)
       const y=evalAll(x)
       view+=`<svg viewBox="0 0 600 190" role="img" aria-label="${esc(spec.title)}" style="touch-action:none;cursor:ew-resize"><path stroke="#b6ceca" fill="none" d="M48 10V160H566"/>`
       if(signed)view+=`<path stroke="#d3dfdc" fill="none" d="M48 ${scale(0)}H566"/>`
       view+=`<path stroke="#6c7475" stroke-dasharray="4" d="M${xx} 9V160"/>`
       y.forEach((v,j)=>{
         const c=['#067766','#c94c1b','#445aa3'][spec.lines[j]?.color??j%3]
         view+=`<polyline stroke="${c}" stroke-width="2.8" fill="none" points="${series.map((r,i)=>(48+i*518/120)+','+scale(r[j])).join(' ')}"/><circle fill="${c}" cx="${xx}" cy="${scale(v)}" r="5"/>`
       })
       view+=`<circle cx="${xx}" cy="160" r="6" fill="#106459" stroke="#fff" stroke-width="2"/>`
       view+=`<g font-size="13" fill="#435a59"><g text-anchor="end"><text x="41" y="19">${num(maxY)}</text><text x="41" y="164">${num(minY)}</text></g><text x="48" y="181">${num(lo)}</text><text x="566" text-anchor="end" y="181">${num(hi)}</text><text x="300" text-anchor="middle" y="181">${esc(spec.axis)}</text></g></svg>`
     }
     if(fns.length){
       const y=evalAll(x)
       view+=y.map((v,i)=>{
         const lineSpec=spec.lines[i]
         const c=['#067766','#c94c1b','#445aa3'][lineSpec?.color??i%3]
         return `<div class="gauge"><span>${esc(lineSpec?.name||('№ '+(i+1)))}</span><i class="${signed?'signed':''}"><b style="width:${Math.abs(v)/peak*(signed?50:100)}%;margin-left:${signed?50+Math.min(0,v/peak)*50:0}%;background:${c}"></b></i><strong>${num(v)}</strong></div>`
       }).join('')
     }
     node.querySelector('.picture').innerHTML=view
   }
   node.paint=paint
   input.oninput=()=>{
     paint()
     if(spec.sync)for(const other of nodes){
       if(other!==node&&getReadingSpec(other.dataset.figure,widgets)?.sync===spec.sync){
         other.querySelector('input').value=input.value
         other.paint?.()
       }
     }
   }
   const pic=node.querySelector('.picture')
   const moveToEvent=e=>{
     const svg=pic.querySelector('svg')
     if(!svg)return
     const pt=svgPoint(svg,e)
     let val
     if(spec.geom==='projection'){
       let deg=-Math.atan2(pt.y-150,pt.x-300)*180/Math.PI
       if(deg>90)deg-=180
       if(deg<-90)deg+=180
       val=snap(deg,lo,hi,step)
     }else{
       const [xMin,xMax]=spec.geom==='noise'?[60,560]:spec.geom==='minkowski_ball'?[340,560]:[48,566]
       val=snap(lo+(hi-lo)*Math.min(1,Math.max(0,(pt.x-xMin)/(xMax-xMin))),lo,hi,step)
     }
     if(Number(input.value)!==val){input.value=val;input.oninput()}
   }
   bindFigureDrag(pic,moveToEvent)
   miniPrediction(node,spec.poe,answers,key==='residual'?{
     question:'Модуль ошибки вырос с 1 до 3. Во сколько раз вырос квадрат ошибки?',
     options:['В 3 раза','В 6 раз','В 9 раз'],correct:2,
     why:'Квадрат ошибки вырос с 1² до 3². Отношение 9 / 1 равно 9.'
   }:null)
   paint()
   const expand=node.querySelector('.expand')
   if(!expand)continue
   node.onkeydown=e=>{
     if(e.key==='Escape'&&node.classList.contains('large'))expand.click()
   }
   expand.onclick=e=>{
     const open=node.classList.toggle('large')
     expand.setAttribute('aria-expanded',String(open))
     e.currentTarget.textContent=open?'Вернуться к тексту':'Крупнее'
     if(open)node.dataset.y=window.scrollY
     else{scrollTo(0,+node.dataset.y);expand.focus({preventScroll:true})}
   }
 }
}
