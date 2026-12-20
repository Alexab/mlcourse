// Miniatures have local state. Figures that share a distribution notify their peers.
import {esc,num} from './plots.js'
const log=x=>x>0?Math.log2(x):0
const entropy=p=>-p*log(p)-(1-p)*log(1-p)
const sigmoid=x=>1/(1+Math.exp(-x))
const widgets={
 residual:['Цена одного промаха','Остаток',-4,4,.1,2,x=>[Math.abs(x),x*x],'Модуль','Квадрат','При удвоении промаха сравните рост двух цен.'],
 alarms:['От балла к решению','Порог',0,1,.05,.5,x=>[.15,.42,.55,.72,.95].map(v=>+(v>=x)), 'Решение','', 'Слева указан балл, справа — решение при заданном пороге. Единица означает тревогу.'],
 votes:['Два голоса против одного','Расстояние до A',.5,2,.05,1,x=>[1/x,1/2+1/3],'Вес A','Сумма B','При расстоянии 1,2 суммы совпадают. Два соседа B остаются на расстояниях 2 и 3.'],
 variance:['Усреднение независимых наблюдений','Размер пакета',1,32,1,4,x=>[4/x,2/Math.sqrt(x)],'Дисперсия','Стандартное отклонение','Для двух равновероятных значений 2 и 6 среднее равно 4 при любом размере пакета.'],
 bernoulli:['Логит и вероятности классов','Логит',-5,5,.1,0,x=>[sigmoid(x),1-sigmoid(x)],'P(1)','P(0)','Сумма равна единице. У отрицательного и положительного исходов разные потери.'],
 soft:['Конкуренция трёх классов','Логит первого класса',-4,4,.1,0,x=>[Math.exp(x),1,1].map(a=>a/(Math.exp(x)+2)),'','','Два остальных логита равны нулю. Изменение первого влияет на все три доли.'],
 prior:['Один вес и два предпочтения','Вес',-3,3,.1,1,w=>[w*w/2,Math.abs(w)],'Нормальное','Лапласа','Высота линии — штраф, то есть минус логарифм плотности без константы. Масштабы равны единице. Сравните рост штрафа около нуля и на концах.'],
 entropy:['Неопределённость двоичного ответа','Доля класса B',0,1,.01,.25,p=>[entropy(p)],'Биты','','Перенесите маркер в точку равновероятных ответов и к краям.'],
 partition:['Вопрос с двумя ветвями','Доля B слева',0,1,.01,.25,p=>[entropy(p),1-entropy(p)],'Осталось, бит','Выигрыш, бит','Ветви равны по размеру. Доля B справа равна единице минус доля слева.'],
 correlation:['Разнообразие голосов','Корреляция двух прогнозов',-1,1,.05,0,r=>[(1+r)/2],'Дисперсия среднего','','Дисперсия каждого прогноза равна единице. Проверьте два совпадающих прогноза.'],
 bayes:['Доля неисправных приборов среди сработавших','Доля неисправных',.001,.999,.001,.01,p=>[.9*p,.1*(1-p),.9*p/(.9*p+.1*(1-p))],'','','Первые две величины — доли верных и ложных тревог среди всех приборов. Третья — доля неисправных среди сработавших.'],
 lda:['Высота плотности в центре','Стандартное отклонение B',.5,3,.1,1,s=>[1/Math.sqrt(2*Math.PI),1/(s*Math.sqrt(2*Math.PI))],'Высота A','Высота B','По горизонтали меняется разброс B. По вертикали отложено значение плотности в нуле, в общем центре. Стандартное отклонение A равно 1.'],
 kl:['Расхождение прогноза и целевого распределения','Вероятность модели',.01,.99,.01,.5,p=>{
   const h=-.3*Math.log(p)-.7*Math.log(1-p)
   return [h,Math.max(0,h-entropy(.3)*Math.LN2)]
 },'Перекрёстная энтропия','KL','Целевая доля 0,3. В точке совпадения KL исчезает, а неопределённость цели остаётся. Обе величины в натах.'],
 chain:['Передача градиента','Выход сигмоиды',.01,.99,.01,.5,p=>[p-1,(p-1)*p*(1-p)],'По выходу','По входу','Метка 1, потеря равна половине квадрата ошибки. Отрицательные значения идут влево от центра. Сравните две производные в насыщении.'],
 dropout:['За сохранение среднего приходится платить','Доля отключения',0,.9,.05,.5,p=>[1,1/(1-p),p/(1-p)],'','','Для входа 1 показаны среднее, выход активного элемента и дисперсия.'],
 forget:['Затухание единичной записи','Коэффициент сохранения',0,1,.01,.9,p=>[p,p**5,p**10],'','','Новых записей нет. Сравните память после одного, пяти и десяти тактов.'],
 gru:['Два пути в одно состояние','Сохранение z',0,1,.05,.75,p=>[.6*p,-.2*(1-p),.8*p-.2],'','','Умножаем прошлое 0,6 на z, а кандидата −0,2 на (1 − z). От нуля в центре положительный вклад идёт вправо, отрицательный влево.'],
 projection:['Поворот оси проекции','Угол, °',-90,90,1,0,null,'','','Отрезки соединяют оранжевые точки с зелёными проекциями. Совместите линию с длинной осью облака.'],
 noise:['Отклонения десяти измерений от сигнала','Уровень шума σ',0,.6,.05,.3,null,'','','Пунктир — истинная зависимость y = sin 2πx, точки — 10 измерений. Отрезок от точки до пунктира — шум измерения. Обучение видит только точки и не знает, где проходит пунктир.'],
 clusters:['Две луны, два определения соседства','Радиус',.05,.75,.01,.24,null,'','','Слева цвет определяется ближайшим центром. Справа соединяем соседей в пределах заданного радиуса и ищем связные группы. Любая точка может продолжать цепочку. Серый цвет показывает изолированные точки.']
}
const names={alarms:['0,15','0,42','0,55','0,72','0,95'],gru:['Прошлое','Новое','Сумма'],bayes:['Верная тревога','Ложная тревога','Отказ при тревоге'],dropout:['Среднее','Выход','Дисперсия'],forget:['1 такт','5 тактов','10 тактов'],soft:['Класс A','Класс B','Класс C']}
function geometry(key,x){
 const line=(x,y,a,b,c='#aec0bd')=>'<line x1="'+x+'" y1="'+y+'" x2="'+a+'" y2="'+b+'" stroke="'+c+'" stroke-width="1.5"/>'
 const point=(x,y,c)=>'<circle cx="'+x+'" cy="'+y+'" r="4" fill="'+c+'"/>'
 let graph='',label
 if(key==='noise'){
   // Same ten standard normal draws as the training sample in generalize (seed 2).
   const z=[0.189053382, -0.522748441, -0.413063543, -2.441467383, 1.799707383, 1.144165872, -0.325422837, 0.773806587, 0.28121067, -0.553822836]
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
   return '<svg viewBox="0 0 600 200" role="img" aria-label="'+label+'">'+graph+'</svg><strong>'+label+'</strong>'
 }
 if(key==='projection'){
   const v=x*Math.PI/180,u=Math.cos(v),w=Math.sin(v)
   const data=[[-3,-2],[-2,-1],[-1,-1],[0,1],[1,0],[2,1],[3,2]]
   let err=0,variance=0
   graph+=line(300-140*u,150+140*w,300+140*u,150-140*w,'#0b7669')
   for(const [a,b] of data){
     const t=a*u+b*w
     variance+=t*t
     err+=(a-t*u)**2+(b-t*w)**2
     graph+=line(300+a*36,150-b*36,300+t*u*36,150-t*w*36)+point(300+a*36,150-b*36,'#c74c1d')+point(300+t*u*36,150-t*w*36,'#087a69')
   }
   label='Дисперсия проекции '+num(variance/data.length)+' · Средний квадрат расстояния до оси '+num(err/data.length)
 }else{
   const pts=Array.from({length:42},(_,i)=>{const a=(i%21)*Math.PI/20;return i<21?[Math.cos(a),Math.sin(a)]:[1-Math.cos(a),.45-Math.sin(a)]})
   const group=pts.map((_,i)=>i),colors=['#087a69','#cc5523','#455fab','#aa3399']
   const dist=([a,b],[c,d])=>Math.hypot(a-c,b-d)
   for(let i=0;i<42;i++)for(let j=0;j<i;j++)if(dist(pts[i],pts[j])<=x){
     const from=group[i],to=group[j]
     group.forEach((g,k)=>{if(g===from)group[k]=to})
   }
   const ids=[...new Set(group)]
   let centres=[[-.5,.5],[1.5,0]],cl
   for(let t=0;t<10;t++){
     cl=pts.map(q=>+(dist(q,centres[1])<dist(q,centres[0])))
     centres=centres.map((_,j)=>{const part=pts.filter((q,i)=>cl[i]===j);return [0,1].map(k=>part.reduce((a,b)=>a+b[k],0)/part.length)})
   }
   pts.forEach(([a,b],i)=>{
     graph+=point(110+78*a,115-78*b,colors[cl[i]])+point(410+78*a,115-78*b,ids.length>4?'#829596':colors[ids.indexOf(group[i])])
   })
   label='Число групп слева — 2, справа — '+ids.length+'.'
 }
 return '<svg viewBox="0 0 600 '+(key==='projection'?300:195)+'" role="img" aria-label="'+label+'">'+graph+'</svg><strong>'+label+'</strong>'
}
export function illustration(name){
 const [title,label,a,b,h,value,,,,note]=widgets[name]
 return '<section class="mini" data-figure="'+name+'"><div class="row spread"><h3>'+title+'</h3><button type="button" class="expand">Крупнее</button></div><div class="picture"></div><label>'+label+' <output></output><input type="range" min="'+a+'" max="'+b+'" step="'+h+'" value="'+value+'"></label><p>'+note+'</p></section>'
}
export function setupFigures(article){
 const nodes=[...article.querySelectorAll('.mini')]
 for(const node of nodes){
   const key=node.dataset.figure,input=node.querySelector('input'),[title,,lo,hi,,,f,l1,l2]=widgets[key]
   // A changing scale would hide the effect of moving the slider.
   const series=f?Array.from({length:121},(_,i)=>f(lo+(hi-lo)*i/120)):[]
   const peak=Math.ceil(Math.max(1,...series.flat().map(Math.abs))*10-1e-10)/10
   const signed=key==='chain'||key==='gru'
   function paint(){
     const x=+input.value
     node.querySelector('output').value=num(x)
     let view=''
     if(!f)view=geometry(key,x)
     else{
       const y=f(x)
       if(['kl','entropy','partition','lda','variance','correlation','prior','votes','bernoulli','forget'].includes(key)){
         const scale=v=>160-145*v/peak,xx=48+(x-lo)*518/(hi-lo)
         view='<svg viewBox="0 0 600 190" role="img" aria-label="'+title+'"><path stroke="#b6ceca" fill="none" d="M48 10V160H566"/><path stroke="#6c7475" stroke-dasharray="4" d="M'+xx+' 9V160"/>'
         y.forEach((v,j)=>{
           const c=['#067766','#c94c1b','#445aa3'][j]
           view+='<polyline stroke="'+c+'" stroke-width="2.8" fill="none" points="'+series.map((r,i)=>(48+i*518/120)+','+scale(r[j])).join(' ')+'"/><circle fill="'+c+'" cx="'+xx+'" cy="'+scale(v)+'" r="5"/>'
         })
         view+='<g font-size="13" fill="#435a59"><g text-anchor="end"><text x="41" y="19">'+num(peak)+'</text><text x="41" y="164">0</text></g><text x="48" y="181">'+num(lo)+'</text><text x="566" text-anchor="end" y="181">'+num(hi)+'</text><text x="300" text-anchor="middle" y="181">'+widgets[key][1]+'</text></g></svg>'
       }
       view+=y.map((v,i)=>'<div class="gauge"><span>'+esc(names[key]?.[i]||[l1,l2][i]||('№ '+(i+1)))+'</span><i class="'+(signed?'signed':'')+'"><b style="width:'+Math.abs(v)/peak*(signed?50:100)+'%;margin-left:'+(signed?50+Math.min(0,v/peak)*50:0)+'%;background:'+['#067766','#c94c1b','#445aa3'][key==='alarms'?0:i%3]+'"></b></i><strong>'+num(v)+'</strong></div>').join('')
     }
     node.querySelector('.picture').innerHTML=view
   }
   node.paint=paint
   input.oninput=()=>{
     paint()
     if(['entropy','partition'].includes(key))for(const other of nodes)if(other!==node&&['entropy','partition'].includes(other.dataset.figure)){
       other.querySelector('input').value=input.value
       other.paint()
     }
   }
   paint()
   node.querySelector('.expand').onclick=e=>{
     const open=node.classList.toggle('large')
     e.currentTarget.textContent=open?'Вернуться к тексту':'Крупнее'
     if(open)node.dataset.y=window.scrollY
     else scrollTo(0,+node.dataset.y)
   }
 }
}
