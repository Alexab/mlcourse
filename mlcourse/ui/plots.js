export const esc=x=>String(x??'').replace(/[<>"'&]/g,c=>({'<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;','&':'&amp;'}[c]))
export const num=x=>x==null?'не определено':typeof x==='number'?String(+x.toPrecision(6)).replace('.',','):esc(x)
export const color=i=>i<0?'#88969b':['#087a69','#cf5728','#4964ac','#9d508f','#ac7616','#528594','#6e8068','#aa3561','#253d77','#775235','#038497','#633f75'][i%12]
export function table(head,rows,active=-1,inputs=null){
 const masked=inputs&&head.map((name,i)=>i>0&&!inputs.includes(name))
 const cell=(value,i)=>masked?.[i]?
   `<td class="demoOutput"><span class="demoValue">${num(value)}</span></td>`:`<td>${num(value)}</td>`
 return `<div class="scroll"><table><thead><tr>${head.map(k=>`<th>${esc(k)}</th>`).join('')}</tr></thead><tbody>${rows.map((r,i)=>`<tr data-i="${i}" class="${i===active?'active':''}">${r.map(cell).join('')}</tr>`).join('')}</tbody></table></div>`
}
const tag=(name,a,b='')=>`<${name} ${Object.entries(a).map(([k,v])=>`${k}="${esc(v)}"`).join(' ')}>${b}</${name}>`
const text=(x,y,s,a={})=>tag('text',{x,y,fill:'#425b5f','font-size':13,'text-anchor':'middle',...a},esc(s))
const path=(d,stroke='#94aaa4',w=1,a={})=>tag('path',{d,fill:'none',stroke,'stroke-width':w,...a})
const svg=(body,h=320,cls='',attr={})=>tag('svg',{viewBox:`0 0 600 ${h}`,class:'plot '+cls,'aria-label':'Схема вычисления',...attr},body)

export function isIsometric(key){
 return /^(11\.01|02\.0[12456]|03\.0[1-5]|04\.0[1-5]|05\.0[12]|X\.07|06\.0[5-8]|07\.|X\.0[13]|X\.1[345]|P\.0[2479])/.test(key||'')
}

const heatImageCache=new Map()
const contourCache=new Map()
const f64Buf=new Float64Array(1)
const u32View=new Uint32Array(f64Buf.buffer)
function lruSet(map,key,val,limit=24){
 if(map.has(key))map.delete(key)
 map.set(key,val)
 if(map.size>limit)map.delete(map.keys().next().value)
}
function hashStr(s){
 let h1=0x811c9dc5,h2=5381
 for(let i=0;i<s.length;i++){
   const c=s.charCodeAt(i)
   h1=Math.imul(h1^c,0x01000193)>>>0
   h2=(Math.imul(h2,33)^c)>>>0
 }
 return h1.toString(36)+':'+h2.toString(36)
}
function hashHeat(z,continuous,bounds){
 let h1=0x811c9dc5,h2=5381,lo=Infinity,hi=-Infinity
 const rows=z.length,cols=rows?z[0].length:0
 for(let i=0;i<rows;i++){
   const row=z[i]
   for(let j=0;j<cols;j++){
     const v=row[j]
     if(v<lo)lo=v
     if(v>hi)hi=v
     f64Buf[0]=Number.isFinite(v)?v:NaN
     const a=u32View[0],b=u32View[1]
     h1=Math.imul(h1^a,0x01000193)>>>0
     h1=Math.imul(h1^b,0x01000193)>>>0
     h2=(Math.imul(h2,33)^a^b)>>>0
   }
 }
 const bKey=bounds?bounds.map(v=>+Number(v).toPrecision(8)).join(','):''
 return {key:`${rows}x${cols}:${continuous?1:0}:${bKey}:${h1.toString(36)}:${h2.toString(36)}`,lo,hi}
}

function matrix(a,box,labels,confusion=false,names=null,extraAttr=''){
 let max=Math.max(1,...a.flat().map(Math.abs))
 return `<div class="matrix" ${extraAttr}><table>${labels?'<tr><th>'+(confusion?'Факт ↓ / ответ →':'№')+'</th>'+labels.map(x=>`<th>${esc(x)}</th>`).join('')+'</tr>':''}${a.map((row,i)=>`<tr>${labels?`<th>${esc(labels[i])}</th>`:''}${row.map((v,j)=>{
 let sel=box&&i>=box[0]&&j>=box[1]&&i<box[0]+box[2]&&j<box[1]+(box[3]??box[2])
 return `<td data-r="${i}" data-c="${j}" style="background:${v<0?'#ffc9ac':'#69caa5'}${Math.round(20+180*Math.abs(v)/max).toString(16).padStart(2,'0')};${sel?'outline:2px solid #ca5e26;outline-offset:-2px':''}">${names?`<b>${esc(names[i][j])}</b>　`:''}${num(v)}</td>`
 }).join('')}</tr>`).join('')}</table></div>`
}

function network(n){
 if(n.playground){
   const layers=n.layers||[]
   const cols=layers.length
   const h=270,w=600
   const xs=layers.map((_,l)=>76+(cols>1?l*(w-152)/(cols-1):0))
   const pos=layers.map((layer,l)=>{
     const nodes=layer.nodes||[]
     const span=Math.min(200,Math.max(60,nodes.length*48))
     return nodes.map((_,i)=>[xs[l],nodes.length===1?h/2-12:h/2-12-span/2+i*span/(nodes.length-1)])
   })
   const sel=n.selected
   let out=''
   for(const [fl,fi,tl,ti,wt] of n.edges||[]){
     const p1=pos[fl]?.[fi],p2=pos[tl]?.[ti]
     if(!p1||!p2)continue
     const active=sel&&((sel[0]===fl&&sel[1]===fi)||(sel[0]===tl&&sel[1]===ti))
     const dim=sel&&!active
     const stroke=wt>=0?'#087a69':'#cf5728'
     const sw=Math.min(5.2,0.8+Math.abs(wt)*1.35)*(active?1.35:1)
     out+=path(`M${p1[0]} ${p1[1]}L${p2[0]} ${p2[1]}`,stroke,sw,{'stroke-opacity':dim?.22:active?.95:.62})
   }
   layers.forEach((layer,l)=>{
     const nodes=layer.nodes||[]
     out+=text(xs[l],18,layer.name||'',{'font-size':12,'font-weight':600,fill:'#51686d'})
     nodes.forEach((node,i)=>{
       const [x,y]=pos[l][i]
       const isSel=sel&&sel[0]===l&&sel[1]===i
       const isHidden=node.flatId!=null
       const r=nodes.length>6?15:20
       const fill=isSel?'#ffdda1':node.kind==='in'?'#e5f1ed':node.kind==='out'?'#ffe5d4':'#f3f8f6'
       const stroke=isSel?'#b44723':color(node.kind==='out'?1:0)
       const sw=isSel?3:1.8
       let g=tag('circle',{cx:x,cy:y,r,fill,stroke,'stroke-width':sw})
       g+=text(x,y+4,node.label??(isHidden?`h${i+1}`:''),{'font-size':nodes.length>6?11:13,'font-weight':600})
       if(node.bias!=null&&nodes.length<=6)g+=text(x,y+r+13,'b='+num(+Number(node.bias).toFixed(2)),{'font-size':10.5,fill:'#51686d'})
       if(isHidden){
         out+=tag('g',{class:`net-node${isSel?' selected':''}`,'data-flat-id':node.flatId,tabindex:0,role:'button','aria-pressed':isSel?'true':'false'},g+tag('title',{},`Нейрон · кликните, чтобы показать полуплоскость`))
       }else{
         out+=tag('g',{class:'net-static'},g)
       }
     })
   })
   const chips=(n.featureToggles||[]).map(t=>`<button type="button" class="chip${t.active?' active':''}" data-toggle-key="${esc(t.key)}" aria-pressed="${t.active?'true':'false'}">${esc(t.label)}</button>`).join('')
   return `<div class="net-playground">${chips?`<div class="net-features"><span>Признаки:</span>${chips}<span class="net-act">Активация: <strong>${esc(n.activation||'tanh')}</strong></span></div>`:''}${svg(out,h,'network',{'aria-label':'Архитектура нейросети'})}</div>`
 }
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

export function buildCartesianParts(s,edit=false,isometric=false){
 let pts=s.points||[],curves=s.lines||[],coords=[...pts,...curves.flatMap(l=>l.xy),...(s.centers||[]),...(s.focus?[s.focus]:[])].filter(([a,b])=>a!==null&&b!==null)
 if(!coords.length&&!s.heat)return null
 function bounds(v){
  let a=Math.min(...v),b=Math.max(...v),pad=(b-a)*.09||1
  return [a-pad,b+pad]
 }
 let [x0,x1,y0,y1]=s.bounds||s.heat?.bounds||[...bounds(coords.map(z=>z[0])),...bounds(coords.map(z=>z[1]))]
 const scale=Math.min(530/(x1-x0),275/(y1-y0))
 const width=isometric?scale*(x1-x0):530,height=isometric?scale*(y1-y0):275
 const left=315-width/2,top=156.5-height/2,bottom=top+height,right=left+width
 const X=x=>left+(x-x0)/(x1-x0)*width,Y=y=>bottom-(y-y0)/(y1-y0)*height
 let heatLayer='',gridLayer='',splitsLayer='',linksLayer='',curvesLayer='',cursorLayer='',markersLayer='',legend=''
 if(s.positiveRegion){
   heatLayer=tag('rect',{x:left,y:top,width,height,fill:'#e1f3eb'})
   heatLayer+=tag('polygon',{points:s.positiveRegion.map(([x,y])=>[X(x),Y(y)].join(',')).join(' '),fill:'#ffe2cb'})
 }
 if(s.heat){
   const z=s.heat.z
   const {key:heatKey,lo,hi}=hashHeat(z,!!s.continuous,s.heat.bounds||s.bounds)
   let dataURL=heatImageCache.get(heatKey)
   if(!dataURL){
     const c=document.createElement('canvas')
     c.width=z[0].length;c.height=z.length
     const ctx=c.getContext('2d')
     z.forEach((row,i)=>row.forEach((v,j)=>{
       ctx.fillStyle=s.continuous?`hsl(165 36% ${95-46*Math.sqrt((v-lo)/(hi-lo||1))}%)`:color(Math.round(v))+'25'
       ctx.fillRect(j,z.length-1-i,1,1)
     }))
     dataURL=c.toDataURL()
     lruSet(heatImageCache,heatKey,dataURL)
   }
   heatLayer=tag('image',{x:left,y:top,width,height,preserveAspectRatio:'none',href:dataURL})
   if(s.continuous){
     const cKey=`${heatKey}:${left.toFixed(2)}:${top.toFixed(2)}:${width.toFixed(2)}:${height.toFixed(2)}`
     let contours=contourCache.get(cKey)
     if(!contours){
       contours=''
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
         if(contour)contours+=path(contour,'#155c555c',1)
       }
       lruSet(contourCache,cKey,contours)
     }
     heatLayer+=contours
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
     gridLayer+=path(`M${x} ${top}V${bottom}`,'#28463e21')+text(x,bottom+23,num(v))
   }
   for(const v of ticks(y0,y1)){
     const y=Y(v)
     gridLayer+=path(`M${left} ${y}H${right}`,'#28463e21')+text(left-5,y+4,num(v),{'text-anchor':'end','font-size':12})
   }
   if(s.axes)gridLayer+=text(left,17,s.axes[1]+' ↑',{'text-anchor':'start','font-weight':600})+text(right,bottom+43,s.axes[0]+' →',{'text-anchor':'end','font-weight':600})
   if(x0<0&&x1>0)gridLayer+=path(`M${X(0)} ${top}V${bottom}`)
   if(y0<0&&y1>0)gridLayer+=path(`M${left} ${Y(0)}H${right}`)
 }
 for(let [level,x,y,u,v] of s.splits||[])splitsLayer+=path(`M${X(x)} ${Y(y)}L${X(u)} ${Y(v)}`,level===s.depth?'#303b98':'#627780',level===s.depth?3:1,{'stroke-dasharray':'5 3'})
 for(let [a,b] of s.links||[]){
   const x=X(b[0]),y=Y(b[1]),dx=x-X(a[0]),dy=y-Y(a[1])
   linksLayer+=path(`M${X(a[0])} ${Y(a[1])}L${x} ${y}`,s.continuous?color(1):'#42696199',s.continuous?2.5:1.6,s.continuous?{}:{'stroke-dasharray':'4 3'})
   if(s.continuous&&Math.hypot(dx,dy)>6)linksLayer+=tag('path',{d:'M0 0L-10 -4V4Z',fill:color(1),transform:`translate(${x} ${y}) rotate(${Math.atan2(dy,dx)*180/Math.PI})`})
 }
 curves.forEach((l,i)=>{
   let start=true,d=''
   for(let [x,y] of l.xy){
     if(x===null||y===null){start=true;continue}
     d+=(start?'M':'L')+X(x)+' '+Y(y);start=false
   }
   if(s.surface){
     curvesLayer+=path(d,'white',6)+path(d,'#be4317',3.3)
     for(let [x,y] of l.xy)curvesLayer+=tag('circle',{cx:X(x),cy:Y(y),r:3.6,fill:'#be4317',stroke:'white'})
   }else if(l.dashed){
     curvesLayer+=path(d,color(l.color??i),2,{'stroke-dasharray':'6 4','stroke-opacity':.75})
   }else if(l.faint){
     curvesLayer+=path(d,color(l.color??i),1.5,{'stroke-opacity':.38});if(!l.label)return
   }else{
     curvesLayer+=path(d,color(l.color??i),2.6)
   }
   legend+=`<span><i class="swatch line" style="background:${s.surface?'#be4317':color(l.color??i)}"></i>${esc(l.label)}</span>`
 })
 const cursorItems=[]
 if(s.cursor!=null){
   const cx=X(s.cursor)
   cursorItems.push({cx,top,bottom,interactive:!!s.cursorParam})
   cursorLayer=path(`M${cx} ${top}V${bottom}`,'#263b68',2.4,{'stroke-dasharray':'7 4',class:'cursor-line'})
   if(s.cursorParam){
     cursorLayer+=tag('line',{x1:cx,y1:top,x2:cx,y2:bottom,stroke:'transparent','stroke-width':14,class:'cursor-hit'})
     cursorLayer+=tag('circle',{cx,cy:top+7,r:4.5,fill:'#263b68',stroke:'white','stroke-width':1.5,class:'cursor-grip'})
   }
 }
 const placed=[]
 function pointLabel(x,y,i){
   const value=s.labels?.[i]??(s.ids?.[i]??i)+1,half=String(value).length*3.8+1
   const radius=i===s.active?21:12
   for(const [xx,yy] of [[x,y-radius],[x,y+radius+7],[x+half+radius,y+4],[x-half-radius,y+4],[x,y-radius-15]]){
     if(yy<top+6||yy>bottom||xx-half<left-4||xx+half>right+4)continue
     if(placed.some(([u,v,r])=>Math.abs(u-xx)<half+r&&Math.abs(v-yy)<13))continue
     if(pts.some(([a,b],j)=>j!==i&&Math.abs(X(a)-xx)<half+7&&Math.abs(Y(b)-yy+4)<(j===s.active?19:12)))continue
     placed.push([xx,yy,half])
     return text(xx,yy,value,{'paint-order':'stroke',stroke:'white','stroke-width':2,'pointer-events':'none'})
   }
   return ''
 }
 let ringsHtml='',dotsHtml='',labelsHtml=''
 const pointItems=[]
 pts.forEach(([a,b,g],i)=>{
   let x=X(a),y=Y(b),r=s.pointRadius??(pts.length>60?3.5:5.7)
   if(i===s.active)ringsHtml+=tag('circle',{cx:x,cy:y,r:r+8,fill:'#fff3ae88',stroke:'#273674','stroke-width':2.8,class:'active-ring'})
   if(s.emphasis?.[i]>0)ringsHtml+=tag('circle',{cx:x,cy:y,r:r+3+Math.min(9,Math.sqrt(s.emphasis?.[i]||0)*2),fill:'none',stroke:color(g),'stroke-width':2,class:'emphasis-ring'})
   if(s.corpus&&g===1)r+=3
   const interactiveDot=Boolean(s.dotParam||s.dotAction||(s.pointDragParams&&i<(s.pointDragParams.params?.length??0)))
   const canDrag=edit&&(s.editableCount==null||i<s.editableCount)
   let cls='dot'+(interactiveDot?' clickable':'')+(canDrag?' draggable':'')
   let attr={'data-point':i,class:cls,fill:color(g),stroke:'white','stroke-width':1.2}
   let tipText=`${s.labels?.[i]??(s.ids?.[i]??i)+1}${s.clusterMode?' · эталон '+'ABCDEFGH'[s.originalLabels?.[i]]+' · группа '+(g+1):''}${s.metrics?.['Первый вопрос']?' · отборов '+s.emphasis[i]:''} · (${num(a)}, ${num(b)})`
   let tip=tag('title',{},tipText)
   const dotTag=g===1?'rect':'circle'
   const dotAttr=g===1?{...attr,x:x-r,y:y-r,width:r*2,height:r*2,rx:1}:{...attr,cx:x,cy:y,r}
   dotsHtml+=tag(dotTag,dotAttr,tip)
   pointItems.push({tag:dotTag,attr:dotAttr,tip:tipText})
   if(s.labels||pts.length<=12)labelsHtml+=pointLabel(x,y,i)
 })
 const pointsLayer=`<g class="pts-rings">${ringsHtml}</g><g class="pts-dots">${dotsHtml}</g><g class="pts-labels">${labelsHtml}</g>`
 const markerItems=[]
 for(let [a,b] of [...(s.markers||[]),...(s.centers||[])]){
   let x=X(a),y=Y(b)
   markerItems.push({kind:'cross',x,y})
   markersLayer+=tag('g',{class:'marker-cross',transform:`translate(${x} ${y})`},path('M-8 0h16M0 -8v16','white',6)+path('M-8 0h16M0 -8v16','#18302f',3))
 }
 if(s.focus&&s.focus[0]!=null&&s.focus[1]!=null){
   let x=X(s.focus[0]),y=Y(s.focus[1])
   const cls=s.focusParam?'marker-cross focus-handle':'marker-cross'
   const ring=s.focusParam?tag('circle',{cx:0,cy:0,r:13,fill:'transparent',stroke:'#106459','stroke-width':1.5,'stroke-dasharray':'3 2',opacity:.7}):''
   markerItems.push({kind:s.focusParam?'focus':'cross',x,y})
   markersLayer+=tag('g',{class:cls,transform:`translate(${x} ${y})`},ring+path('M-8 0h16M0 -8v16','white',6)+path('M-8 0h16M0 -8v16','#18302f',3))
 }
 if(s.lineHandles&&s.lineHandles.p1&&s.lineHandles.p2){
   const p1=s.lineHandles.p1,p2=s.lineHandles.p2
   const x1h=X(p1[0]),y1h=Y(p1[1]),x2h=X(p2[0]),y2h=Y(p2[1])
   markerItems.push({kind:'line-seg',x1:x1h,y1:y1h,x2:x2h,y2:y2h})
   markersLayer+=tag('line',{class:'line-handle-bar',x1:x1h,y1:y1h,x2:x2h,y2:y2h,stroke:'#b44723','stroke-width':1.6,'stroke-dasharray':'4 3',opacity:.75,'pointer-events':'none'})
   ;[p1,p2].forEach((pt,idx)=>{
     const hx=X(pt[0]),hy=Y(pt[1])
     markerItems.push({kind:'handle',idx,x:hx,y:hy})
     markersLayer+=tag('circle',{class:'line-handle','data-handle':idx,cx:hx,cy:hy,r:7,fill:'#fff',stroke:'#b44723','stroke-width':2.8},tag('title',{},'Перетащите, чтобы изменить прямую'))
   })
 }
 if(s.radiusParam&&s.radiusCenter&&s.state?.params?.[s.radiusParam]!=null){
   const [cx,cy]=s.radiusCenter,eps=s.state.params[s.radiusParam]
   const hx=X(cx+eps),hy=Y(cy)
   markerItems.push({kind:'radius',x:hx,y:hy})
   markersLayer+=tag('circle',{class:'radius-handle',cx:hx,cy:hy,r:6.5,fill:'#fff',stroke:'#263b68','stroke-width':2.5},tag('title',{},'Перетащите для изменения радиуса ε'))
 }
 if(s.classNames)legend+=s.classNames.map((name,j)=>`<span><i class="swatch${j===1?' square':''}" style="background:${color(j)}"></i>${esc(name)}</span>`).join('')
 else if(s.clusterMode&&s.centers)legend+=s.centers.map((_,j)=>`<span><i class="swatch" style="background:${color(j)}"></i>Группа ${j+1}</span>`).join('')
 else if(edit&&!s.regression)legend+=' <span>● A　■ B</span>'
 const hasDirectDrag=Boolean(edit||s.focusParam||s.cursorParam||s.radiusParam||s.lineHandles||s.pointDragParams||s.clickStart)
 const h=s.axes?345:323
 const trim=isometric?Math.max(0,Math.min(left-55,600-right-30)):0
 const viewBox=`${trim} 0 ${600-2*trim} ${h}`
 const boundsArr=[x0,x1,y0,y1,left,width,bottom,height]
 const boundsJson=JSON.stringify(boundsArr)
 const cls=(edit?'edit ':'')+(hasDirectDrag?'interactive':'')
 const layers={
   heat:heatLayer,
   grid:gridLayer,
   splits:splitsLayer,
   links:linksLayer,
   curves:curvesLayer,
   cursor:cursorLayer,
   points:pointsLayer,
   markers:markersLayer
 }
 const clipRect={x:left-5,y:top-7,width:width+10,height:height+14}
 return {
   h,viewBox,boundsArr,boundsJson,cls:cls.trim(),edit:!!edit,clipRect,layers,
   ringsHtml,dotsHtml,labelsHtml,pointItems,cursorItems,markerItems,legend,
   meta:{bounds:boundsArr,left,top,right,bottom,width,height,X,Y,curves,diagram:!!s.diagram,sub:s}
 }
}

function renderCartesianHtml(parts,slot='main',seq=null){
 const clip=`clip-${Math.random().toString(36).slice(3)}`
 const cr=parts.clipRect
 const svgBody=`<defs><clipPath id="${clip}"><rect x="${cr.x}" y="${cr.y}" width="${cr.width}" height="${cr.height}"/></clipPath></defs>`+
   `<g class="layer-heat" clip-path="url(#${clip})" data-h="${hashStr(parts.layers.heat)}">${parts.layers.heat}</g>`+
   `<g class="layer-grid" data-h="${hashStr(parts.layers.grid)}">${parts.layers.grid}</g>`+
   `<g class="layer-body" clip-path="url(#${clip})">`+
     `<g class="layer-splits" data-h="${hashStr(parts.layers.splits)}">${parts.layers.splits}</g>`+
     `<g class="layer-links" data-h="${hashStr(parts.layers.links)}">${parts.layers.links}</g>`+
     `<g class="layer-curves" data-h="${hashStr(parts.layers.curves)}">${parts.layers.curves}</g>`+
     `<g class="layer-cursor" data-h="${hashStr(parts.layers.cursor)}">${parts.layers.cursor}</g>`+
     `<g class="layer-points" data-h="${hashStr(parts.layers.points)}">${parts.layers.points}</g>`+
     `<g class="layer-markers" data-h="${hashStr(parts.layers.markers)}">${parts.layers.markers}</g>`+
   `</g>`+
   `<g class="layer-crosshair" clip-path="url(#${clip})" pointer-events="none"><line class="cross-v" stroke="#526a6d" stroke-width="1" stroke-dasharray="3 3" hidden/><line class="cross-h" stroke="#526a6d" stroke-width="1" stroke-dasharray="3 3" hidden/><g class="cross-dots"></g></g>`
 const attr={viewBox:parts.viewBox,'data-bounds':parts.boundsJson}
 if(seq!=null)attr['data-render-seq']=String(seq)
 return `<div class="plot-wrap" data-slot="${esc(slot)}">${svg(svgBody,parts.h,parts.cls,attr)}<div class="legend" data-h="${hashStr(parts.legend)}">${parts.legend}</div>${seq!=null?'<div class="plot-tooltip" hidden></div>':''}</div>`
}

export function cartesian(s,edit=false,isometric=false){
 const parts=buildCartesianParts(s,edit,isometric)
 if(!parts)return ''
 return renderCartesianHtml(parts)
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

function buildBlocks(s,edit,key,angle){
 const iso=isIsometric(key)
 const blocks=[]
 if(s.ribbon){
   const cell=(name,i)=>{
     const t=s.ribbonSteps?'button':'div',step=s.ribbonSteps?` type="button" data-step="${s.ribbonSteps[i]}" title="Показать раунд, где строка ${i+1} проверочная"`:''
     return '<'+t+step+' class="'+(name==='A'||name==='Обучение'?'cool':'warm')+'" style="'+(i===s.divide?'margin-left:20px':'')+'">'+(i+1)+'<br>'+esc(name.length===1?name:name==='Обучение'?'Обуч.':'Пров.')+'</'+t+'>'
   }
   blocks.push({id:'ribbon',kind:'html',html:'<div class="ribbon">'+s.ribbon.map(cell).join('')+'</div>'})
 }
 if(s.preview){
   blocks.push({id:'preview',kind:'html',html:'<h3>'+(s.preview.title||('Строки '+s.preview.first+'–'+(s.preview.first+s.rows.length-1)))+'</h3>'+table(s.columns,s.rows,s.active)})
 }
 const mainParts=buildCartesianParts(s,edit,iso)
 if(s.surface){
   blocks.push({id:'landscape',kind:'landscape',mainParts,surfaceHtml:surface(s,angle)})
 }else if(mainParts){
   blocks.push({id:'main',kind:'cartesian',slot:'main',parts:mainParts})
 }
 if(s.vectorStep){
   const {memory:m,gradient:g,total:v,eta}=s.vectorStep
   const h=s.state.params.mode===1
     ?'<h3>Следующий шаг по пакету</h3>'+table(['Ось','Градиент пакета','Сдвиг'],g.map((x,j)=>['xy'[j],x,-eta*x]))
     :'<h3>Следующий шаг · из чего складывается направление</h3>'+table(['Ось','Инерция','Градиент пакета','Сумма','Сдвиг'],m.map((x,j)=>['xy'[j],x,g[j],v[j],-eta*v[j]]))
   blocks.push({id:'vectorStep',kind:'html',html:h})
 }
 if(s.gates){
   const {old,new:write,retain,write:i,output:o,candidate,value,h}=s.gates
   blocks.push({id:'gates',kind:'html',html:'<div class="gates">'+['Сохранено|'+num(retain)+' × '+num(s.gates.previous)+'|'+num(old),'Записано|'+num(i)+' × '+num(candidate)+'|'+num(write),'Состояние|Сумма|'+num(value),'Выход|'+(o==null?'Без изменения':num(o)+' × tanh(c)')+'|'+num(h)].map(str=>'<div>'+str.split('|').map(v=>'<span>'+v+'</span>').join('')+'</div>').join('')+'</div>'})
 }
 if(s.network)blocks.push({id:s.network.playground?'network-pg':'network',kind:'html',html:network(s.network)})
 if(s.tree)blocks.push({id:'tree',kind:'html',html:tree(s.tree)})
 if(s.dendro)blocks.push({id:'dendro',kind:'html',html:dendro(s.dendro)})
 if(s.inset){
   const insetParts=buildCartesianParts({points:s.inset.map(p=>[...p,0]),focus:s.insetFocus},false,false)
   if(insetParts)blocks.push({id:'inset',kind:'cartesian',slot:'inset',heading:'Покрытие правил · n по горизонтали, p по вертикали',parts:insetParts})
 }
 if(s.comparison){
   const compParts=buildCartesianParts(s.comparison,false,!!s.clusterMode&&!s.comparison.axes)
   if(compParts)blocks.push({id:'comparison',kind:'cartesian',slot:'comparison',heading:s.comparison.title,parts:compParts})
 }
 if(s.distances)blocks.push({id:'distances',kind:'html',html:'<h3>Расстояния между текущими группами</h3>'+matrix(s.distances.values,null,s.distances.axes)})
 if(s.matrixTitle)blocks.push({id:'matrixTitle',kind:'html',html:'<h3>'+esc(s.matrixTitle)+'</h3>'})
 if(s.matrix)blocks.push({id:'matrix',kind:'html',html:matrix(s.matrix,s.matrixBox,s.matrixLabels||s.matrixAxes,!!s.matrixLabels,s.matrixNames)})
 if(s.observations){
   blocks.push({id:'observations',kind:'html',html:'<h3>Балл, факт и решение по каждой записи</h3><div class="observations">'+s.observations.map(([score,fact,alarm])=>{
     const cell=fact?(alarm?'TP':'FN'):(alarm?'FP':'TN')
     return `<div class="${alarm?'alarm':''} ${fact!==alarm?'mistake':''}"><b>${num(score)}</b><span>${fact?'Отказ':'Норма'}</span><strong>${cell}</strong></div>`
   }).join('')+'</div><small>Тёмная черта сверху означает тревогу. Ошибочные решения выделены оранжевым.</small>'})
 }
 if(s.matrices?.length){
   const mHtml=s.matrices.map(([k,m])=>`<h3>${esc(k)}</h3>`+matrix(m,k==='Отклик'?s.outputBox:null,null,false,null,k==='Отклик'&&s.outputBox?'data-output-matrix="1"':'')).join('')
   blocks.push({id:'matrices',kind:'html',html:mHtml})
 }
 if(s.bars){
   const bHtml=s.marginBars&&!s.bars.some(v=>v[1])?'<p>Все отступы равны нулю. Пока ансамбль воздерживается на каждом объекте.</p>':(s.marginBars?'<h4>Отступы M по объектам · слева номер, справа значение</h4>':'')+bars(s.bars,s.activeBar??(!s.points?s.active:null),s.barScale,s.barSelection)
   blocks.push({id:'bars',kind:'html',html:bHtml})
 }
 return blocks
}

export function charts(s,edit,key,angle){
 return buildBlocks(s,edit,key,angle).map(b=>{
   if(b.kind==='landscape')return `<div class="landscape"><div><strong>Поверхность Q(x, y)</strong><div class="mesh">${b.surfaceHtml}</div></div><div><strong>Вид сверху</strong>${b.mainParts?renderCartesianHtml(b.mainParts,'main'):''}</div></div>`
   if(b.kind==='cartesian')return (b.heading?`<h3>${esc(b.heading)}</h3>`:'')+renderCartesianHtml(b.parts,b.slot)
   return b.html
 }).join('')
}

function patchLayerPoints(layerEl,parts){
 const dotsGroup=layerEl.querySelector('.pts-dots')
 if(!dotsGroup||dotsGroup.children.length!==parts.pointItems.length)return false
 const items=parts.pointItems
 for(let i=0;i<items.length;i++){
   if(dotsGroup.children[i].tagName.toLowerCase()!==items[i].tag)return false
 }
 const ringsGroup=layerEl.querySelector('.pts-rings')
 const labelsGroup=layerEl.querySelector('.pts-labels')
 if(ringsGroup)ringsGroup.innerHTML=parts.ringsHtml
 if(labelsGroup)labelsGroup.innerHTML=parts.labelsHtml
 for(let i=0;i<items.length;i++){
   const el=dotsGroup.children[i],it=items[i]
   for(const [k,v] of Object.entries(it.attr)){
     const cur=el.getAttribute(k)
     const next=String(v)
     if(cur!==next)el.setAttribute(k,next)
   }
   const tip=el.querySelector('title')
   if(tip&&tip.textContent!==it.tip)tip.textContent=it.tip
 }
 return true
}

function patchLayerCursor(layerEl,parts){
 if(!parts.cursorItems.length){
   if(layerEl.children.length)layerEl.innerHTML=''
   return true
 }
 const item=parts.cursorItems[0]
 const line=layerEl.querySelector('.cursor-line')
 const hit=layerEl.querySelector('.cursor-hit')
 const grip=layerEl.querySelector('.cursor-grip')
 if(!line||(item.interactive&&(!hit||!grip))||(!item.interactive&&hit))return false
 line.setAttribute('d',`M${item.cx} ${item.top}V${item.bottom}`)
 if(hit){
   hit.setAttribute('x1',item.cx);hit.setAttribute('x2',item.cx)
   hit.setAttribute('y1',item.top);hit.setAttribute('y2',item.bottom)
 }
 if(grip){
   grip.setAttribute('cx',item.cx);grip.setAttribute('cy',item.top+7)
 }
 return true
}

function patchCartesianWrap(wrap,parts){
 const svgEl=wrap.querySelector('svg.plot')
 if(!svgEl)return false
 const boundsChanged=svgEl.getAttribute('data-bounds')!==parts.boundsJson
 svgEl.setAttribute('viewBox',parts.viewBox)
 svgEl.setAttribute('data-bounds',parts.boundsJson)
 svgEl.setAttribute('class',('plot '+parts.cls).trim())
 if(boundsChanged)wrap._hideCrosshair?.()
 const rect=svgEl.querySelector('defs clipPath rect')
 if(rect){
   rect.setAttribute('x',parts.clipRect.x);rect.setAttribute('y',parts.clipRect.y)
   rect.setAttribute('width',parts.clipRect.width);rect.setAttribute('height',parts.clipRect.height)
 }
 for(const name of ['heat','grid','splits','links','curves','cursor','points','markers']){
   const layerEl=svgEl.querySelector('.layer-'+name)
   if(!layerEl)return false
   const nextHtml=parts.layers[name]
   const h=hashStr(nextHtml)
   if(layerEl.dataset.h!==h){
     let patched=false
     if(name==='points')patched=patchLayerPoints(layerEl,parts)
     else if(name==='cursor')patched=patchLayerCursor(layerEl,parts)
     if(!patched)layerEl.innerHTML=nextHtml
     layerEl.dataset.h=h
   }
 }
 const legendEl=wrap.querySelector('.legend')
 if(legendEl){
   const lh=hashStr(parts.legend)
   if(legendEl.dataset.h!==lh){legendEl.innerHTML=parts.legend;legendEl.dataset.h=lh}
 }
 wrap._plotMeta=parts.meta
 return true
}

function attachCrosshair(wrap){
 if(wrap._hasCrosshair)return
 wrap._hasCrosshair=true
 const svgEl=wrap.querySelector('svg.plot')
 const tip=wrap.querySelector('.plot-tooltip')
 if(!svgEl||!tip)return
 const hide=()=>{
   const v=svgEl.querySelector('.layer-crosshair .cross-v')
   const h=svgEl.querySelector('.layer-crosshair .cross-h')
   const dots=svgEl.querySelector('.layer-crosshair .cross-dots')
   if(v)v.setAttribute('hidden','')
   if(h)h.setAttribute('hidden','')
   if(dots)dots.replaceChildren()
   tip.hidden=true
 }
 wrap._hideCrosshair=hide
 svgEl.addEventListener('pointermove',e=>{
   const meta=wrap._plotMeta
   if(!meta||meta.diagram||wrap._dragging){hide();return}
   const ctm=svgEl.getScreenCTM()
   if(!ctm)return
   const u=new DOMPoint(e.clientX,e.clientY).matrixTransform(ctm.inverse())
   const {left,right,top,bottom,width,height,bounds,X,Y,curves}=meta
   if(u.x<left||u.x>right||u.y<top||u.y>bottom){hide();return}
   const [x0,x1,y0,y1]=bounds
   // A marker has area. While hovering it, use its exact coordinates for
   // both the crosshair and the interpolation of the comparison curves.
   const dot=e.target.closest('.dot[data-point]')
   const point=dot&&meta.sub.points?.[Number(dot.dataset.point)]
   const dx=point?point[0]:x0+(u.x-left)/width*(x1-x0)
   const dy=point?point[1]:y0+(bottom-u.y)/height*(y1-y0)
   if(point){u.x=X(dx);u.y=Y(dy)}
   const cv=svgEl.querySelector('.layer-crosshair .cross-v')
   const ch=svgEl.querySelector('.layer-crosshair .cross-h')
   const cdots=svgEl.querySelector('.layer-crosshair .cross-dots')
   if(cv){cv.removeAttribute('hidden');cv.setAttribute('x1',u.x);cv.setAttribute('x2',u.x);cv.setAttribute('y1',top);cv.setAttribute('y2',bottom)}
   if(ch){ch.removeAttribute('hidden');ch.setAttribute('x1',left);ch.setAttribute('x2',right);ch.setAttribute('y1',u.y);ch.setAttribute('y2',u.y)}
   const origin=point?'Точка':'Курсор'
   const rows=[`<div class="tip-coord">${origin} · x = ${num(point?dx:+dx.toPrecision(4))}, y = ${num(point?dy:+dy.toPrecision(4))}</div>`]
   let dotHtml=''
   curves.forEach((l,i)=>{
     if(!l.label||!l.xy||l.xy.length<2||l.dashed)return
     // Skip pure vertical indicator lines
     if(l.xy.length===2&&l.xy[0][0]!=null&&l.xy[1][0]!=null&&Math.abs(l.xy[0][0]-l.xy[1][0])<1e-12)return
     let bestY=null,bestDist=Infinity
     for(let k=0;k<l.xy.length-1;k++){
       const p0=l.xy[k],p1=l.xy[k+1]
       if(p0[0]==null||p0[1]==null||p1[0]==null||p1[1]==null)continue
       const minX=Math.min(p0[0],p1[0]),maxX=Math.max(p0[0],p1[0])
       if(dx<minX||dx>maxX)continue
       const span=p1[0]-p0[0]
       if(Math.abs(span)<1e-12)continue
       const yv=p0[1]+(dx-p0[0])/span*(p1[1]-p0[1])
       const dist=Math.abs(yv-dy)
       if(dist<bestDist){bestDist=dist;bestY=yv}
     }
     if(bestY!=null&&Number.isFinite(bestY)){
       const c=meta.sub.surface?'#be4317':color(l.color??i)
       const py=Y(bestY)
       if(py>=top-4&&py<=bottom+4){
         dotHtml+=`<circle cx="${u.x}" cy="${py}" r="3.8" fill="${c}" stroke="white" stroke-width="1.3"/>`
       }
       rows.push(`<div class="tip-row"><i style="background:${c}"></i><span>${esc(l.label)}</span><strong>${num(+bestY.toPrecision(4))}</strong></div>`)
     }
   })
   if(cdots)cdots.innerHTML=dotHtml
   if(rows.length>1)rows.splice(1,0,'<div class="tip-curves">Значения линий при этом x</div>')
   tip.innerHTML=rows.join('')
   tip.hidden=false
   const box=wrap.getBoundingClientRect()
   const rx=e.clientX-box.left,ry=e.clientY-box.top
   const tw=tip.offsetWidth||160,th=tip.offsetHeight||48
   const tx=rx+14+tw>box.width?Math.max(4,rx-tw-12):rx+14
   const ty=ry+14+th>box.height?Math.max(4,ry-th-10):ry+14
   tip.style.left=tx+'px';tip.style.top=ty+'px'
 })
 svgEl.addEventListener('pointerleave',hide)
 svgEl.addEventListener('pointercancel',hide)
}

export function renderCharts(container,s,edit,key,angle,seq){
 const blocks=buildBlocks(s,edit,key,angle)
 const sig=blocks.map(b=>b.id).join('|')
 if(container.dataset.layoutSig===sig){
   let ok=true
   for(const b of blocks){
     const blockEl=container.querySelector(`:scope > [data-block="${b.id}"]`)
     if(!blockEl){ok=false;break}
     if(b.kind==='landscape'){
       const mesh=blockEl.querySelector('.mesh')
       const mh=hashStr(b.surfaceHtml)
       if(mesh&&mesh.dataset.h!==mh){mesh.innerHTML=b.surfaceHtml;mesh.dataset.h=mh}
       const wrap=blockEl.querySelector('.plot-wrap[data-slot="main"]')
       if(b.mainParts&&(!wrap||!patchCartesianWrap(wrap,b.mainParts))){ok=false;break}
     }else if(b.kind==='cartesian'){
       const hEl=blockEl.querySelector(':scope > h3')
       if(b.heading&&hEl&&hEl.textContent!==b.heading)hEl.textContent=b.heading
       const wrap=blockEl.querySelector(`.plot-wrap[data-slot="${b.slot}"]`)
       if(!wrap||!patchCartesianWrap(wrap,b.parts)){ok=false;break}
     }else{
       const h=hashStr(b.html)
       if(blockEl.dataset.h!==h){blockEl.innerHTML=b.html;blockEl.dataset.h=h}
     }
   }
   if(ok){
     container.setAttribute('data-render-seq',String(seq))
     container.querySelectorAll('svg').forEach(el=>el.setAttribute('data-render-seq',String(seq)))
     return
   }
 }
 container.innerHTML=blocks.map(b=>{
   if(b.kind==='landscape'){
     return `<div class="plot-block" data-block="${b.id}"><div class="landscape"><div><strong>Поверхность Q(x, y)</strong><div class="mesh" data-h="${hashStr(b.surfaceHtml)}">${b.surfaceHtml}</div></div><div><strong>Вид сверху</strong>${b.mainParts?renderCartesianHtml(b.mainParts,'main',seq):''}</div></div></div>`
   }
   if(b.kind==='cartesian'){
     return `<div class="plot-block" data-block="${b.id}">${b.heading?`<h3>${esc(b.heading)}</h3>`:''}${renderCartesianHtml(b.parts,b.slot,seq)}</div>`
   }
   return `<div class="plot-block" data-block="${b.id}" data-h="${hashStr(b.html)}">${b.html}</div>`
 }).join('')
 container.dataset.layoutSig=sig
 for(const b of blocks){
   if(b.kind==='landscape'&&b.mainParts){
     const wrap=container.querySelector(`.plot-wrap[data-slot="main"]`)
     if(wrap){wrap._plotMeta=b.mainParts.meta;attachCrosshair(wrap)}
   }else if(b.kind==='cartesian'){
     const wrap=container.querySelector(`.plot-wrap[data-slot="${b.slot}"]`)
     if(wrap){wrap._plotMeta=b.parts.meta;attachCrosshair(wrap)}
   }
 }
 container.setAttribute('data-render-seq',String(seq))
 container.querySelectorAll('svg').forEach(el=>el.setAttribute('data-render-seq',String(seq)))
}
