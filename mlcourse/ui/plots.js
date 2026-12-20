export const esc=x=>String(x??'').replace(/[<>"'&]/g,c=>({'<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;','&':'&amp;'}[c]))
export const num=x=>x==null?'не определено':typeof x==='number'?String(+x.toPrecision(6)).replace('.',','):esc(x)
export const color=i=>i<0?'#88969b':['#087a69','#cf5728','#4964ac','#9d508f','#ac7616','#528594','#6e8068','#aa3561','#253d77','#775235','#038497','#633f75'][i%12]
export function table(head,rows,active=-1){
 return `<div class="scroll"><table><thead><tr>${head.map(k=>`<th>${esc(k)}</th>`).join('')}</tr></thead><tbody>${rows.map((r,i)=>`<tr data-i="${i}" class="${i===active?'active':''}">${r.map(v=>`<td>${num(v)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`
}
const tag=(name,a,b='')=>`<${name} ${Object.entries(a).map(([k,v])=>`${k}="${esc(v)}"`).join(' ')}>${b}</${name}>`
const text=(x,y,s,a={})=>tag('text',{x,y,fill:'#425b5f','font-size':13,'text-anchor':'middle',...a},esc(s))
const path=(d,stroke='#94aaa4',w=1,a={})=>tag('path',{d,fill:'none',stroke,'stroke-width':w,...a})
const svg=(body,h=320,cls='',attr={})=>tag('svg',{viewBox:`0 0 600 ${h}`,class:'plot '+cls,'aria-label':'Схема вычисления',...attr},body)

function matrix(a,box,labels,confusion=false,names=null){
 let max=Math.max(1,...a.flat().map(Math.abs))
 return `<div class="matrix"><table>${labels?'<tr><th>'+(confusion?'Факт ↓ / ответ →':'№')+'</th>'+labels.map(x=>`<th>${esc(x)}</th>`).join('')+'</tr>':''}${a.map((row,i)=>`<tr>${labels?`<th>${esc(labels[i])}</th>`:''}${row.map((v,j)=>{
 let sel=box&&i>=box[0]&&j>=box[1]&&i<box[0]+box[2]&&j<box[1]+(box[3]??box[2])
 return `<td style="background:${v<0?'#ffc9ac':'#69caa5'}${Math.round(20+180*Math.abs(v)/max).toString(16).padStart(2,'0')};${sel?'outline:2px solid #ca5e26;outline-offset:-2px':''}">${names?`<b>${esc(names[i][j])}</b>　`:''}${num(v)}</td>`
 }).join('')}</tr>`).join('')}</table></div>`
}
function network(n){
 let pos=[[76,74],[76,226],[298,74],[298,226],[516,150]]
 let out='',edges=[[0,2],[1,2],null,[0,3],[1,3],null,[2,4],[3,4],null]
 for(let j=0;j<edges.length;j++){
 let ab=edges[j];if(!ab)continue
 let [[x,y],[u,v]]=ab.map(i=>pos[i])
 let f=n.phase===0?j<6:n.phase===1?j>=6:n.phase===2?j>=6:n.phase===3?j<6:j===n.edge
 out+=path(`M${x} ${y}L${u} ${v}`,f?'#d25c27':'#779892',f?5:1.6)
 let r=y===v?.5:.35
 out+=text(x+r*(u-x),y+r*(v-y)-8,num(+n.weights[j].toFixed(4)),{'paint-order':'stroke',stroke:'white','stroke-width':3,'font-weight':f?700:500})
 }
 n.layers.flat().forEach((a,i)=>{
 let [x,y]=pos[i]
 out+=tag('circle',{cx:x,cy:y,r:38,fill:([0,3].includes(n.phase)?[2,3].includes(i):[1,2].includes(n.phase)?i===4:n.phase===5)?'#ffdda1':'#e5f4ed',stroke:color(0),'stroke-width':2})
 out+=text(x,y-5,['x₁','x₂','h₁','h₂','p'][i],{'font-size':16,'font-weight':600})+text(x,y+15,a==null?'?':num(+a.toFixed(5)))
 if(i>=2&&!n.noBias){const j=[2,5,8][i-2];out+=text(x,y+56,(i===4?'c = ':'b = ')+num(n.weights[j]),j===n.edge?{fill:'#b44723','font-weight':700}:{})}
 })
 return svg(out+text(300,315,n.removed&&n.phase===5?'Пересчёт после удаления параметра':n.removed&&n.phase===4?'Оценка изменения потери при удалении':['Входы → скрытые нейроны','Скрытые нейроны → выход','← Ошибка выходного нейрона','← Ошибки скрытых нейронов','Численная проверка выбранной производной','Повторный расчёт с новыми весами →'][n.phase]),332)
}
function tree(nodes){
 let out='',x=[300,150,450,75,225,375,525],y=[32,114,114,203,203,203,203]
 for(let i=1;i<7;i++){
 let j=Math.floor((i-1)/2)
 out+=path(`M${x[j]} ${y[j]}L${x[i]} ${y[i]}`)+text((x[i]+x[j])/2,(y[i]+y[j])/2-5,i%2?'да':'нет')
 }
 return svg(out+nodes.map((v,i)=>tag('rect',{x:x[i]-47,y:y[i]-17,width:94,height:34,rx:9,fill:i<3?'#d9ece6':v==='B'?'#ffdabd':'#b8e4d7'})+text(x[i],y[i]+5,v)).join(''),235)
}
function dendro(d){
 let hi=Math.max(...d.path.flatMap(p=>p[1]),.01,d.h||0)
 const y=v=>265-232*v/hi
 return svg([0,.25,.5,.75,1].map(u=>text(35,y(hi*u)+4,(hi*u).toFixed(2),{'font-size':12,'text-anchor':'end'})).join('')+d.path.map(([xx,yy])=>path(xx.map((x,j)=>`${j?'L':'M'}${x*5.6+20} ${y(yy[j])}`).join(''),color(0),2)).join('')+
 d.labels.map((v,i)=>text(48+56*i,289,d.names?.[i]??v,{fill:color(d.groups[v]),'font-weight':700,'font-size':16})).join('')+(d.h==null?'':path(`M40 ${y(d.h)}H590`,color(1),2,{'stroke-dasharray':'5 3'})),302)
}
function bars(values,active,scale,selection){
 let max=scale??Math.max(...values.map(a=>Math.abs(a[1])),1e-10)
 return '<div class="bars">'+values.map(([k,v],i)=>`<div class="${i===active?'highlight':''}"><span>${esc(k)}</span><b style="background:${color(selection&&(i<selection[0]||i>=selection[1])?-1:v<0?1:0)};width:${100*Math.abs(v)/max}%"></b><em>${num(v)}</em></div>`).join('')+'</div>'
}
export function cartesian(s,edit=false,isometric=false){
 let pts=s.points||[],curves=s.lines||[], coords=[...pts,...curves.flatMap(l=>l.xy),...(s.centers||[]),...(s.focus?[s.focus]:[])].filter(([a,b])=>a!==null&&b!==null)
 if(!coords.length&&!s.heat)return ''
 function bounds(v){
  let a=Math.min(...v),b=Math.max(...v),pad=(b-a)*.09||1
  return [a-pad,b+pad]
 }
 let [x0,x1,y0,y1]=s.bounds||s.heat?.bounds||[...bounds(coords.map(z=>z[0])),...bounds(coords.map(z=>z[1]))]
 const scale=Math.min(530/(x1-x0),275/(y1-y0))
 const width=isometric?scale*(x1-x0):530,height=isometric?scale*(y1-y0):275
 const left=315-width/2,top=156.5-height/2,bottom=top+height,right=left+width
 const X=x=>left+(x-x0)/(x1-x0)*width,Y=y=>bottom-(y-y0)/(y1-y0)*height
 let bg='',body='',legend=''
 if(s.positiveRegion){
    bg=tag('rect',{x:left,y:top,width,height,fill:'#e1f3eb'})
    bg+=tag('polygon',{points:s.positiveRegion.map(([x,y])=>[X(x),Y(y)].join(',')).join(' '),fill:'#ffe2cb'})
 }
 if(s.heat){
    const c=document.createElement('canvas'),z=s.heat.z
    c.width=z[0].length;c.height=z.length
    const ctx=c.getContext('2d')
    const vals=z.flat(),lo=Math.min(...vals),hi=Math.max(...vals)
    z.forEach((row,i)=>row.forEach((v,j)=>{
      ctx.fillStyle=s.continuous?`hsl(165 36% ${95-46*Math.sqrt((v-lo)/(hi-lo||1))}%)`:color(Math.round(v))+'25'
      ctx.fillRect(j,z.length-1-i,1,1)
    }))
    bg=tag('image',{x:left,y:top,width,height,preserveAspectRatio:'none',href:c.toDataURL()})
    if(s.continuous){
      // Linear interpolation along grid edges for each level set.
      for(let f of [.004,.015,.04,.08,.14,.24,.4,.65]){
        const level=lo+(hi-lo)*f
        let contour=''
        for(let i=0;i<z.length-1;i++)for(let j=0;j<z[i].length-1;j++){
          const values=[z[i][j],z[i][j+1],z[i+1][j+1],z[i+1][j]]
          const x=[0,1,1,0],y=[0,0,1,1];let draw=false
          for(let a=0;a<4;a++){
            const b=(a+1)%4
            if((values[a]<level)===(values[b]<level))continue
            const r=(level-values[a])/(values[b]-values[a])
            contour+=(draw?'L':'M')+(left+width*(j+x[a]+r*(x[b]-x[a]))/(z[i].length-1))+' '+(bottom-height*(i+y[a]+r*(y[b]-y[a]))/(z.length-1))
            draw=!draw
          }
        }
        bg+=path(contour,'#155c555c',1)
      }
    }
 }
 function ticks(a,b){
   const target=(b-a)/6,base=10**Math.floor(Math.log10(target))
   const step=base*([1,2,2.5,5,10].find(f=>f*base>=target)||10)
   const start=Math.ceil(a/step-1e-10)
   return Array.from({length:Math.max(0,Math.floor(b/step+1e-10)-start+1)},(_,i)=>+((start+i)*step).toPrecision(6))
 }
 if(!s.diagram){
 for(const v of (s.axes?.[0]==='Степень полинома'?[1,2,3,4,5,6,7,8,9,10,11,12]:ticks(x0,x1))){
   const x=X(v)
   bg+=path(`M${x} ${top}V${bottom}`,'#28463e21')+text(x,bottom+18,num(v))
 }
 for(const v of ticks(y0,y1)){
   const y=Y(v)
   bg+=path(`M${left} ${y}H${right}`,'#28463e21')+text(left-5,y+4,num(v),{'text-anchor':'end','font-size':12})
 }
 if(s.axes)bg+=text(left,13,s.axes[1]+' ↑',{'text-anchor':'start','font-weight':600})+text(right,bottom+38,s.axes[0]+' →',{'text-anchor':'end','font-weight':600})
 if(x0<0&&x1>0)bg+=path(`M${X(0)} ${top}V${bottom}`)
 if(y0<0&&y1>0)bg+=path(`M${left} ${Y(0)}H${right}`)
 }
 for(let [level,x,y,u,v] of s.splits||[])body+=path(`M${X(x)} ${Y(y)}L${X(u)} ${Y(v)}`,level===s.depth?'#303b98':'#627780',level===s.depth?3:1,{'stroke-dasharray':'5 3'})
 for(let [a,b] of s.links||[]){
   const x=X(b[0]),y=Y(b[1]),dx=x-X(a[0]),dy=y-Y(a[1])
   body+=path(`M${X(a[0])} ${Y(a[1])}L${x} ${y}`,s.continuous?color(1):'#42696199',s.continuous?2.5:1.6,s.continuous?{}:{'stroke-dasharray':'4 3'})
   if(s.continuous&&Math.hypot(dx,dy)>6)body+=tag('path',{d:'M0 0L-10 -4V4Z',fill:color(1),transform:`translate(${x} ${y}) rotate(${Math.atan2(dy,dx)*180/Math.PI})`})
 }
 curves.forEach((l,i)=>{
  let start=true,d=''
  for(let [x,y] of l.xy){
   if(x===null||y===null){start=true;continue}
   d+=(start?'M':'L')+X(x)+' '+Y(y);start=false
  }
  if(s.surface){
    body+=path(d,'white',6)+path(d,'#be4317',3.3)
    for(let [x,y] of l.xy)body+=tag('circle',{cx:X(x),cy:Y(y),r:3.6,fill:'#be4317',stroke:'white'})
  }else if(l.faint){body+=path(d,color(l.color??i),1.5,{'stroke-opacity':.38});if(!l.label)return}
  else body+=path(d,color(l.color??i),2.6)
  legend+=`<span><i class="swatch line" style="background:${s.surface?'#be4317':color(l.color??i)}"></i>${esc(l.label)}</span>`
 })
 if(s.cursor!=null)body+=path(`M${X(s.cursor)} ${top}V${bottom}`,'#263b68',2.4,{'stroke-dasharray':'7 4'})
 const placed=[]
 function pointLabel(x,y,i){
    const value=s.labels?.[i]??(s.ids?.[i]??i)+1, half=String(value).length*3.8+1
    const radius=i===s.active?21:12
    for(const [xx,yy] of [[x,y-radius],[x,y+radius+7],[x+half+radius,y+4],[x-half-radius,y+4],[x,y-radius-15]]){
       if(yy<top+6||yy>bottom||xx-half<left-4||xx+half>right+4)continue
       if(placed.some(([u,v,r])=>Math.abs(u-xx)<half+r&&Math.abs(v-yy)<13))continue
       if(pts.some(([a,b],j)=>j!==i&&Math.abs(X(a)-xx)<half+7&&Math.abs(Y(b)-yy+4)<(j===s.active?19:12)))continue
       placed.push([xx,yy,half])
       return text(xx,yy,value,{'paint-order':'stroke',stroke:'white','stroke-width':2,'pointer-events':'none'})
    }
    return '' // Crowded points retain their identifiers on hover and in the table.
 }
 pts.forEach(([a,b,g],i)=>{
    let x=X(a),y=Y(b),r=s.pointRadius??(pts.length>60?3.5:5.7)
    if(i===s.active)body+=tag('circle',{cx:x,cy:y,r:r+8,fill:'#fff3ae88',stroke:'#273674','stroke-width':2.8})
    if(s.emphasis?.[i]>0)body+=tag('circle',{cx:x,cy:y,r:r+3+Math.min(9,Math.sqrt(s.emphasis?.[i]||0)*2),fill:'none',stroke:color(g),'stroke-width':2})
    if(s.corpus&&g===1)r+=3
    let attr={'data-point':i,class:'dot',fill:color(g),stroke:'white','stroke-width':1.2}
    let tip=tag('title',{},`${s.labels?.[i]??(s.ids?.[i]??i)+1}${s.clusterMode?' · эталон '+'ABCDEFGH'[s.originalLabels?.[i]]+' · группа '+(g+1):''}${s.metrics?.['Первый вопрос']?' · отборов '+s.emphasis[i]:''} · (${num(a)}, ${num(b)})`)
    body+=g===1?tag('rect',{...attr,x:x-r,y:y-r,width:r*2,height:r*2,rx:1},tip):tag('circle',{...attr,cx:x,cy:y,r},tip)
    if(s.labels||pts.length<=12)body+=pointLabel(x,y,i)
 })
 for(let [a,b] of [...(s.markers||[]),...(s.centers||[]),...(s.focus?[s.focus]:[])]){
    let x=X(a),y=Y(b)
    body+=path(`M${x-8} ${y}h16 M${x} ${y-8}v16`,'white',6)+path(`M${x-8} ${y}h16 M${x} ${y-8}v16`,'#18302f',3)
 }
 if(s.classNames)legend+=s.classNames.map((name,j)=>`<span><i class="swatch${j===1?' square':''}" style="background:${color(j)}"></i>${esc(name)}</span>`).join('')
 else if(s.clusterMode&&s.centers)legend+=s.centers.map((_,j)=>`<span><i class="swatch" style="background:${color(j)}"></i>Группа ${j+1}</span>`).join('')
 else if(edit&&!s.regression)legend+=' <span>● A　■ B</span>'
 const clip=`clip-${Math.random().toString(36).slice(3)}`
 const trim=isometric?Math.max(0,Math.min(left-55,600-right-30)):0
 return svg(bg+`<clipPath id="${clip}"><rect x="${left-5}" y="${top-7}" width="${width+10}" height="${height+14}"/></clipPath><g clip-path="url(#${clip})">${body}</g>`,s.axes?341:323,edit?'edit':'',{viewBox:`${trim} 0 ${600-2*trim} ${s.axes?341:323}`,'data-bounds':JSON.stringify([x0,x1,y0,y1,left,width,bottom,height])})+`<div class="legend">${legend}</div>`
}

// Orthographic projection of the same sampled loss as the contour map.
export function surface(s,angle=64){
 const z=s.heat.z,hi=Math.max(...z.flat())||1,span=s.heat.bounds[1]
 const c=Math.cos(angle*Math.PI/180),d=Math.sin(angle*Math.PI/180)
 const depth=(x,y)=>(x*d+y*c)/span
 const project=([x,y,q])=>[300+184*(x*c-y*d)/span,315-77*depth(x,y)-190*q/hi]
 const line=(points,stroke,width=1,attr={})=>path(points.map((p,i)=>(i?'L':'M')+project(p).join(' ')).join(''),stroke,width,attr)
 const label=(p,str)=>{const [x,y]=project(p);return text(x,y,str,{'font-size':21,'font-weight':650})}
 let html='',faces=[]
 const node=(i,j)=>[span*(2*j/(z.length-1)-1),span*(2*i/(z.length-1)-1),z[i][j]]
 for(let i=0;i<z.length-1;i+=2)for(let j=0;j<z.length-1;j+=2){
    let face=[node(i,j),node(i+2,j),node(i+2,j+2),node(i,j+2)]
    const f=face.reduce((v,p)=>v+p[2],0)/(4*hi)
    faces.push([depth(...node(i+1,j+1)),tag('polygon',{points:face.map(p=>project(p).join(',')).join(' '),
        stroke:'#397e7d','stroke-width':.85,fill:'hsl('+(155+42*f)+' 45% '+(92-55*Math.sqrt(f))+'%)'})])
 }
 html+=line([[-span,0,0],[span,0,0]],'#47706d')+line([[0,-span,0],[0,span,0]],'#47706d')
 html+=faces.sort((a,b)=>b[0]-a[0]).map(v=>v[1]).join('')
 const axis=[-span,Math.sign(d||1)*span,0]
 html+=line([axis,[-span,axis[1],hi]],'#254b54',2)+label([-span,axis[1],hi*1.07],'Q')
 html+=label([span*1.15,0,z[(z.length-1)/2].at(-1)],'x')+label([0,span*1.13,z.at(-1)[(z.length-1)/2]],'y')
 const pts=s.surface.filter(([x,y])=>Math.max(Math.abs(x),Math.abs(y))<=span)
 html+=line(pts,'#fff',8)+line(pts,'#bd3c16',4)
 pts.forEach((v,i)=>{
   const [cx,cy]=project(v),last=i===s.surface.length-1
   html+=tag('circle',{cx,cy,r:last?10:4.5,stroke:'#fff','stroke-width':2,fill:last?'#1e2b4d':'#bd3c16'},tag('title',{},'Q = '+num(v[2])))
 })
 return svg(html,440,'surface',{'aria-label':'Траектория на поверхности Q(x, y)'})
}
export function charts(s,edit,key,angle){
 let html=cartesian(s,edit,/^(11\.01|02\.0[12456]|03\.0[1-5]|04\.0[1-5]|05\.0[12]|X\.07|06\.0[5-8]|07\.|X\.0[13]|X\.1[345]|P\.0[2479])/.test(key))
 if(s.surface)html='<div class="landscape"><div><strong>Поверхность Q(x, y)</strong><div class="mesh">'+surface(s,angle)+'</div></div><div><strong>Вид сверху</strong>'+html+'</div></div>'
 if(s.ribbon){
   // With ribbonSteps a cell is a button that opens the round where this row is held out.
   const cell=(name,i)=>{
     const tag=s.ribbonSteps?'button':'div',step=s.ribbonSteps?` type="button" data-step="${s.ribbonSteps[i]}" title="Показать раунд, где строка ${i+1} проверочная"`:''
     return '<'+tag+step+' class="'+(name==='A'||name==='Обучение'?'cool':'warm')+'" style="'+(i===s.divide?'margin-left:20px':'')+'">'+(i+1)+'<br>'+esc(name.length===1?name:name==='Обучение'?'Обуч.':'Пров.')+'</'+tag+'>'
   }
   html='<div class="ribbon">'+s.ribbon.map(cell).join('')+'</div>'+html
 }
 if(s.vectorStep){
   const {memory:m,gradient:g,total:v,eta}=s.vectorStep
   if(s.state.params.mode===1)html+='<h3>Следующий шаг по пакету</h3>'+table(['Ось','Градиент пакета','Сдвиг'],g.map((x,j)=>['xy'[j],x,-eta*x]))
   else html+='<h3>Следующий шаг · из чего складывается направление</h3>'+table(['Ось','Инерция','Градиент пакета','Сумма','Сдвиг'],m.map((x,j)=>['xy'[j],x,g[j],v[j],-eta*v[j]]))
 }
 if(s.gates){
   const {old,new:write,retain,write:i,output:o,candidate,value,h}=s.gates
   html+='<div class="gates">'+['Сохранено|'+num(retain)+' × '+num(s.gates.previous)+'|'+num(old),'Записано|'+num(i)+' × '+num(candidate)+'|'+num(write),'Состояние|Сумма|'+num(value),'Выход|'+(o==null?'Без изменения':num(o)+' × tanh(c)')+'|'+num(h)].map((s,i)=>'<div>'+s.split('|').map(v=>'<span>'+v+'</span>').join('')+'</div>').join('')+'</div>'
 }
 if(s.preview)html='<h3>'+(s.preview.title||('Строки '+s.preview.first+'–'+(s.preview.first+s.rows.length-1)))+'</h3>'+table(s.columns,s.rows,s.active)+html
 if(s.network)html+=network(s.network)
 if(s.tree)html+=tree(s.tree)
 if(s.dendro)html+=dendro(s.dendro)
 if(s.inset)html+='<h3>Покрытие правил · n по горизонтали, p по вертикали</h3>'+cartesian({points:s.inset.map(p=>[...p,0]),focus:s.insetFocus})
 if(s.comparison)html+='<h3>'+esc(s.comparison.title)+'</h3>'+cartesian(s.comparison,false,!!s.clusterMode)
 if(s.distances)html+='<h3>Расстояния между текущими группами</h3>'+matrix(s.distances.values,null,s.distances.axes)
 if(s.matrixTitle)html+='<h3>'+esc(s.matrixTitle)+'</h3>'
 if(s.matrix)html+=matrix(s.matrix,s.matrixBox,s.matrixLabels||s.matrixAxes,!!s.matrixLabels,s.matrixNames)
 if(s.observations){
   html+='<h3>Балл, факт и решение по каждой записи</h3><div class="observations">'+s.observations.map(([score,fact,alarm])=>{
     const cell=fact?(alarm?'TP':'FN'):(alarm?'FP':'TN')
     return `<div class="${alarm?'alarm':''} ${fact!==alarm?'mistake':''}"><b>${num(score)}</b><span>${fact?'Отказ':'Норма'}</span><strong>${cell}</strong></div>`
   }).join('')+'</div><small>Тёмная черта сверху означает тревогу. Ошибочные решения выделены оранжевым.</small>'
 }
 for(let [key,m] of s.matrices||[])html+=`<h3>${esc(key)}</h3>`+matrix(m,key==='Отклик'?s.outputBox:null)
 if(s.bars)html+=s.marginBars&&!s.bars.some(v=>v[1])?'<p>Все отступы равны нулю. Пока ансамбль воздерживается на каждом объекте.</p>':(s.marginBars?'<h4>Отступы M по объектам · слева номер, справа значение</h4>':'')+bars(s.bars,s.activeBar??(!s.points?s.active:null),s.barScale,s.barSelection)
 return html
}
