// Service journal of the page: sections entered and left, actions, errors, freezes.
// Typed text (programs, notes, answers) is never recorded.
const queue=[],tab=(sessionStorage.mlTab??=Math.random().toString(36).slice(2,10))
let route=null,since=0,lastAction='',calls=[],burstAt=0
const session=()=>document.querySelector('meta[name=session]').content
export function note(kind,data={}){
 queue.push({kind,route:location.hash||'#home',at:Date.now(),...data})
 if(queue.length>=150)flush()
}
export async function flush(final=false){
 if(!queue.length)return
 const events=queue.splice(0,300)
 try{
   const response=await fetch('/api/journal',{method:'POST',keepalive:final,headers:{'Content-Type':'application/json','X-MLCourse':session()},body:JSON.stringify({action:'add',tab,events})})
   if(!response.ok)throw Error('journal')
 }catch{if(!final&&queue.length<600)queue.unshift(...events)}
}
let view=null,viewStart=0
export function changeView(next){
 if(view===next)return
 const now=Date.now()
 note('tab',{route,view:next,fromView:view,ms:view?now-viewStart:0})
 view=next;viewStart=now
}
export function enter(hash){
 if(route===hash)return
 leave()
 route=hash;since=Date.now();lastAction=''
 note('enter',{route:hash})
}
export function leave(){
 if(route==null)return
 if(view)changeView(null)
 note('leave',{route,ms:Date.now()-since})
 route=null
}
// Counts API calls: a storm of requests is a typical cause of a frozen page.
export function apiCall(op){
 const now=Date.now()
 calls.push(now);while(calls[0]<now-1000)calls.shift()
 if(calls.length>25&&now-burstAt>10000){burstAt=now;note('burst',{count:calls.length,op,last:lastAction})}
}
function label(el){
 return (el.id||el.dataset.goto||el.dataset.tab||el.dataset.step||el.getAttribute('href')||'')+' '+(el.textContent||el.title||'').trim().replace(/\s+/g,' ').slice(0,40)
}
let lastClick=['',0]
document.addEventListener('click',e=>{
 const el=e.target.closest('button,a,summary,[data-point],.ribbon>*')
 if(!el)return
 const target=label(el).trim(),now=Date.now()
 if(lastClick[0]===target&&now-lastClick[1]<300)return
 lastClick=[target,now];lastAction=target
 note('click',{target})
},true)
const pending=new Map()
document.addEventListener('input',e=>{
 const el=e.target,key=el.dataset?.key||(el.id==='step'||el.id==='angle'||el.id==='speed'?el.id:null)
 if(!key)return
 clearTimeout(pending.get(key))
 pending.set(key,setTimeout(()=>{lastAction=key+' = '+el.value;note('set',{key,value:el.value})},700))
},true)
window.addEventListener('error',e=>note('error',{msg:String(e.message).slice(0,500),file:e.filename,line:e.lineno,col:e.colno,stack:e.error?.stack?.slice(0,1500)}))
window.addEventListener('unhandledrejection',e=>{if(!e.reason?.logged)note('error',{msg:String(e.reason?.message??e.reason).slice(0,500),stack:e.reason?.stack?.slice(0,1500)})})
document.addEventListener('visibilitychange',()=>{note(document.hidden?'hide':'show');if(document.hidden)flush(true);tick=performance.now()})
window.addEventListener('pageshow',e=>{if(e.persisted)enter(location.hash||'#home')})
window.addEventListener('pagehide',()=>{leave();flush(true)})
// A timer that fires late means the page did not respond for that long.
let tick=performance.now()
setInterval(()=>{
 const now=performance.now(),lag=now-tick-1000
 tick=now
 if(lag>2000&&!document.hidden)note('freeze',{ms:Math.round(lag),last:lastAction})
},1000)
try{
 new PerformanceObserver(list=>{for(const t of list.getEntries())if(t.duration>1000)note('longtask',{ms:Math.round(t.duration),last:lastAction})}).observe({type:'longtask',buffered:true})
}catch{}
setInterval(()=>{if(route)note('beat',{visible:!document.hidden})},15000)
setInterval(()=>flush(),5000)
