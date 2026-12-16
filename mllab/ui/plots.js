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

function matrix(a,box,labels,confusion=false){
 let max=Math.max(1,...a.flat().map(Math.abs))
 return `<div class="matrix"><table>${labels?'<tr><th>'+(confusion?'Факт ↓ / ответ →':'№')+'</th>'+labels.map(x=>`<th>${esc(x)}</th>`).join('')+'</tr>':''}${a.map((row,i)=>`<tr>${labels?`<th>${esc(labels[i])}</th>`:''}${row.map((v,j)=>{
 let sel=box&&i>=box[0]&&j>=box[1]&&i<box[0]+box[2]&&j<box[1]+box[2]
 return `<td style="background:${v<0?'#ffc9ac':'#69caa5'}${Math.round(20+180*Math.abs(v)/max).toString(16).padStart(2,'0')};${sel?'outline:2px solid #ca5e26;outline-offset:-2px':''}">${num(v)}</td>`
 }).join('')}</tr>`).join('')}</table></div>`
}
function network(n){
 let pos=[[76,74],[76,226],[298,74],[298,226],[516,150]]
 let out='',edges=[[0,2],[1,2],null,[0,3],[1,3],null,[2,4],[3,4],null]
 for(let j=0;j<edges.length;j++){
 let ab=edges[j];if(!ab)continue
 let [[x,y],[u,v]]=ab.map(i=>pos[i])
 let f=j===n.edge
 out+=path(`M${x} ${y}L${u} ${v}`,f?'#d25c27':'#779892',f?5:1.6)
 let r=y===v?.5:.35
 out+=text(x+r*(u-x),y+r*(v-y)-8,num(n.weights[j]),{'font-weight':f?700:500})
 }
 n.layers.flat().forEach((a,i)=>{
 let [x,y]=pos[i]
 out+=tag('circle',{cx:x,cy:y,r:38,fill:'#e5f4ed',stroke:color(0),'stroke-width':2})
 out+=text(x,y-5,['x₁','x₂','h₁','h₂','p'][i],{'font-size':16,'font-weight':600})+text(x,y+15,num(+a.toFixed(5)))
 if(i>=2){const j=[2,5,8][i-2];out+=text(x,y+56,'b = '+num(n.weights[j]),j===n.edge?{fill:'#b44723','font-weight':700}:{})}
 })
 return svg(out+text(300,315,n.reverse?'← Ошибка распространяется от выхода':'Вычисление от входа к выходу →'),332)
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
 return svg(d.path.map(([xx,yy])=>path(xx.map((x,j)=>`${j?'L':'M'}${x*5.6+20} ${y(yy[j])}`).join(''),color(0),2)).join('')+
 d.labels.map((v,i)=>text(48+56*i,289,v,{fill:color(d.groups[v]),'font-weight':700,'font-size':16})).join('')+(d.h==null?'':path(`M10 ${y(d.h)}H590`,color(1),2,{'stroke-dasharray':'5 3'})),302)
}
function bars(values){
 let max=Math.max(...values.map(a=>Math.abs(a[1])),1e-10)
 return '<div class="bars">'+values.map(([k,v])=>`<div><span>${esc(k)}</span><b style="background:${color(v<0?1:0)};width:${100*Math.abs(v)/max}%"></b><em>${num(v)}</em></div>`).join('')+'</div>'
}
export function cartesian(s,edit=false,isometric=false){
 let pts=s.points||[],curves=s.lines||[], coords=[...pts,...curves.flatMap(l=>l.xy),...(s.centers||[]),...(s.focus?[s.focus]:[])].filter(([a,b])=>a!==null&&b!==null)
 if(!coords.length&&!s.heat)return ''
 function bounds(v){
  let a=Math.min(...v),b=Math.max(...v),pad=(b-a)*.09||1
  return [a-pad,b+pad]
 }
 let [x0,x1,y0,y1]=s.heat?.bounds||[...bounds(coords.map(z=>z[0])),...bounds(coords.map(z=>z[1]))]
 const scale=Math.min(530/(x1-x0),275/(y1-y0))
 const width=isometric?scale*(x1-x0):530,height=isometric?scale*(y1-y0):275
 const left=315-width/2,top=156.5-height/2,bottom=top+height,right=left+width
 const X=x=>left+(x-x0)/(x1-x0)*width,Y=y=>bottom-(y-y0)/(y1-y0)*height
 let bg='',body='',legend=''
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
 for(let i=0;i<=5;i++){
  const x=left+i*width/5,y=bottom-i*height/5
  bg+=path(`M${x} ${top}V${bottom} M${left} ${y}H${right}`,'#28463e21')+text(x,bottom+18,num(+(x0+(x1-x0)*i/5).toPrecision(3)))+text(left-5,y+4,num(+(y0+(y1-y0)*i/5).toPrecision(3)),{'text-anchor':'end','font-size':11})
 }
 if(x0<0&&x1>0)bg+=path(`M${X(0)} ${top}V${bottom}`)
 if(y0<0&&y1>0)bg+=path(`M${left} ${Y(0)}H${right}`)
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
  body+=path(d,color(i),2.6)
  legend+=`<span><i class="swatch" style="background:${color(i)}"></i>${esc(l.label)}</span>`
 })
 pts.forEach(([a,b,g],i)=>{
    let x=X(a),y=Y(b),r=pts.length>60?3.5:5.7
    if(s.emphasis?.[i]>0||i===s.active)body+=tag('circle',{cx:x,cy:y,r:r+3+Math.min(9,Math.sqrt(s.emphasis?.[i]||0)*2),fill:'none',stroke:i===s.active?'#302927':color(g),'stroke-width':2})
    let attr={'data-point':i,class:'dot',fill:color(g),stroke:'white','stroke-width':1.2}
    let tip=tag('title',{},`${s.labels?.[i]??(s.ids?.[i]??i)+1}${s.clusterMode?' · эталон '+'AB'[s.originalLabels[i]]+' · группа '+(g+1):''} · (${num(a)}, ${num(b)})`)
    body+=g===1?tag('rect',{...attr,x:x-r,y:y-r,width:r*2,height:r*2,rx:1},tip):tag('circle',{...attr,cx:x,cy:y,r},tip)
    if(s.labels||pts.length<=12)body+=text(x,y-11,s.labels?.[i]??(s.ids?.[i]??i)+1)
 })
 for(let [a,b] of [...(s.centers||[]),...(s.focus?[s.focus]:[])]){
    let x=X(a),y=Y(b)
    body+=path(`M${x-8} ${y}h16 M${x} ${y-8}v16`,'white',6)+path(`M${x-8} ${y}h16 M${x} ${y-8}v16`,'#18302f',3)
 }
 if(s.classNames)legend+=s.classNames.map((name,j)=>`<span><i class="swatch" style="background:${color(j)}"></i>${esc(name)}</span>`).join('')
 else if(s.clusterMode)legend+=s.centers.map((_,j)=>`<span><i class="swatch" style="background:${color(j)}"></i>Группа ${j+1}</span>`).join('')
 else if(edit&&!s.regression)legend+=' <span>● A　■ B</span>'
 const clip=`clip-${Math.random().toString(36).slice(3)}`
 const trim=isometric?Math.max(0,Math.min(left-55,600-right-30)):0
 return svg(bg+`<clipPath id="${clip}"><rect x="${left-5}" y="${top-7}" width="${width+10}" height="${height+14}"/></clipPath><g clip-path="url(#${clip})">${body}</g>`,323,edit?'edit':'',{viewBox:`${trim} 0 ${600-2*trim} 323`,'data-bounds':JSON.stringify([x0,x1,y0,y1,left,width,bottom,height])})+`<div class="legend">${legend}</div>`
}

export function charts(s,edit,key){
 let html=cartesian(s,edit,/^(11\.01|02\.0[1-5]|03\.0[123]|04\.0[1-5]|06\.0[56]|07\.|X\.0[13]|X\.1[345]|P\.0[2479])/.test(key))
 if(s.network)html+=network(s.network)
 if(s.tree)html+=tree(s.tree)
 if(s.dendro)html+=dendro(s.dendro)
 if(s.inset)html+='<h3>Покрытие правил · n по горизонтали, p по вертикали</h3>'+cartesian({points:s.inset.map(p=>[...p,0]),focus:s.insetFocus})
 if(s.comparison)html+='<h3>'+esc(s.comparison.title)+'</h3>'+cartesian(s.comparison,false,!!s.clusterMode)
 if(s.distances)html+='<h3>Расстояния между текущими группами</h3>'+matrix(s.distances.values,null,s.distances.axes)
 if(s.matrixTitle)html+='<h3>'+esc(s.matrixTitle)+'</h3>'
 if(s.matrix)html+=matrix(s.matrix,s.matrixBox,s.matrixLabels||s.matrixAxes,!!s.matrixLabels)
 for(let [key,m] of s.matrices||[])html+=`<h3>${esc(key)}</h3>`+matrix(m,key==='Отклик'?s.outputBox:null)
 if(s.bars)html+=bars(s.bars)
 return html
}
