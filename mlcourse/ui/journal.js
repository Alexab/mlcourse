// Local diagnostics. Never enqueue labels, typed input, answer indices or exception text.
const uid=()=>Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,'0')).join('')
const tab=uid(),queue=[],pending=new Map(),session=()=>document.querySelector('meta[name=session]').content
const channel=typeof BroadcastChannel==='undefined'?null:new BroadcastChannel('mlcourse-journal')
const learning=new Set(['mini','poe','help','task_start','study'])
const privateOps=new Set(['review','check','diagnostic','forecast','transfer','hint','prep','case_check','reflection'])
const routePattern=/^#(?:home|map|labs|history|demo|help|cases(?:\/(?:ai4i|robot2|robot4|robot24|meter|iot))?|chapter\/(?:[0-9]{2}|P|X)|(?:lesson|demo)\/(?:[0-9]{2}|X|P)\.[0-9]{2}(?:\/[0-9]{1,2})?(?:\/s[0-9]{2}-[0-9]{1,3})?)$/
const safeRoute=h=>routePattern.test(h)?h:'#home'
const loss={overflow:0,rejected:0,filtered:0,confirmed:0,retried:0}
let state={mode:'off',epoch:null},visit=uid(),action=uid(),seq=0,inFlight=null
let route=null,view=null,viewStart=0,since=0,tick=performance.now(),printing=false,printStart=0,printEnd=0
let visibleAt=0,background=0,active=0,lastInput=0,series=null,timer
let hidden=document.hidden,focused=document.hasFocus(),running=false,modal=false,study=0
let calls=[],burstAt=0,source='direct',lastControl,keyboard=false,repeat=false
const modeOk=()=>state.chosen&&state.mode!=='off'
function clearChanges(){
 for(const p of pending.values())clearTimeout(p.timer)
 pending.clear()
 clearTimeout(timer);series=null
}
export function configureJournal(next,broadcast=false){
 if(!next)return
 if(next.epoch!==state.epoch){
   loss.filtered+=queue.length+pending.size+Number(!!series)
   queue.length=0;clearChanges()
   visit=uid();action=uid();calls=[];lastControl=undefined
   since=visibleAt=lastInput=Date.now();viewStart=since;study=active=background=0
 }
 state=next
 if(broadcast)channel?.postMessage({run:state.run,epoch:state.epoch})
 window.dispatchEvent(new CustomEvent('ml-journal',{detail:next}))
}
const post=async(body,final=false)=>{
 const response=await fetch('/api/journal',{method:'POST',keepalive:final,headers:{'Content-Type':'application/json','X-MLCourse':session()},body:JSON.stringify(body)})
 if(!response.ok)throw Error('journal')
 return response.json()
}
async function sync(){
 const old=state.epoch
 try{
   const next=await post({action:'state'})
   if(old===state.epoch&&next.epoch!==old)configureJournal(next)
 }catch{} // no recursive errors from the journal
}
if(channel)channel.onmessage=sync
setInterval(sync,10000)

export function trace(){
 return {tab,visit,action_id:action,request:uid(),epoch:state.epoch}
}
export function delivery(){
 return {...loss,tab,pending:queue.length+pending.size+Number(!!series)}
}
function event(kind,data={}){
 const unit=route?.match(/^#(?:lesson|demo)\/([0-9PX]{1,2}\.[0-9]{2})/)?.[1]
 return {kind,route,unit,at:Date.now(),id:uid(),seq:++seq,action_id:action,visit,...data}
}
function enqueue(e){
 if(queue.length>=600){
   const cheap=queue.findIndex(x=>['beat','click','render'].includes(x.kind))
   loss.overflow++
   if(cheap<0)return
   queue.splice(cheap,1)
 }
 queue.push(e)
 if(queue.length>=100&&!inFlight)void send(false)
}
function endSeries(){
 clearTimeout(timer)
 if(series)enqueue(series)
 series=null
}
export function note(kind,data={}){
 if(!modeOk()||state.mode==='technical'&&(learning.has(kind)||privateOps.has(data.op)))return
 if(kind!=='beat')endSeries()
 enqueue(event(kind,data))
}
function commitChanges(){
 for(const p of pending.values()){clearTimeout(p.timer);enqueue(p.event)}
 pending.clear();endSeries()
}
async function send(final){
 if(inFlight)return inFlight
 if(!modeOk()||!queue.length)return true
 const epoch=state.epoch,events=queue.slice(0,100)
 inFlight=(async()=>{
   try{
     const r=await post({action:'add',tab,events,epoch},final)
     if(state.epoch!==epoch)return false
     if(r.state?.epoch!==epoch){await sync();return false}
     const ack=new Map(r.acknowledgements.map(a=>[a.id,a.status]))
     let retry=false
     for(const e of events){
       const status=ack.get(e.id)
       if(!status||status==='retry'){retry=true;loss.retried++;continue}
       if(status==='saved'||status==='duplicate')loss.confirmed++
       else if(status==='disabled'||status==='stale')loss.filtered++
       else loss.rejected++
       const i=queue.indexOf(e)
       if(i!==-1)queue.splice(i,1)
     }
     return !retry
   }catch{loss.retried+=events.length;return false}
   finally{inFlight=null}
 })()
 return inFlight
}
export async function flush(final=false,periodic=false){
 checkpoint(periodic)
 commitChanges()
 for(let n=0;queue.length&&n<8;n++){
   if(!await send(final))break
 }
 return delivery()
}
// Close the interval using the *previous* visibility and focus state.
// Technical time describes a visit. Study time is a subset, never added to it.
function account(now=Date.now()){
 if(route){
   if(hidden)background+=Math.max(0,now-visibleAt)
   else{
     const ms=Math.max(0,Math.min(now,lastInput+60000)-visibleAt)
     active+=ms
     if(state.mode==='full'&&focused&&!running&&!printing&&!modal&&view&&route.startsWith('#lesson/'))study+=ms
   }
 }
 visibleAt=now
}
function checkpoint(periodic=false){
 account()
 if(study>0&&(!periodic||study>=10000)){
   note('study',{view,ms:study})
   study=0
 }
}
function interaction(){
 account()
 lastInput=visibleAt
}
export function pythonBusy(value){
 account()
 running=value
}
window.addEventListener('blur',()=>{account();focused=false})
window.addEventListener('focus',()=>{account();focused=true})
const dialog=document.querySelector('#dialog')
if(dialog)new MutationObserver(()=>{account();modal=dialog.open}).observe(dialog,{attributes:true,attributeFilter:['open']})
export function changeView(next){
 if(view===next)return
 checkpoint()
 commitChanges()
 const now=Date.now()
 note('tab',{view:next,fromView:view,ms:view?now-viewStart:0})
 view=next;viewStart=now
}
export function enter(hash){
 const next=safeRoute(hash)
 if(route===next)return
 leave()
 route=next;since=visibleAt=lastInput=Date.now();visit=uid();study=active=background=0
 note('enter',{source})
 source='direct'
}
export function leave(){
 if(route===null)return
 commitChanges()
 if(view)changeView(null)
 account()
 note('leave',{ms:Date.now()-since,active_ms:active,background_ms:background})
 route=null
}
export function apiCall(op){
 if(!modeOk()||op==='journal'||op==='update-page'||state.mode==='technical'&&privateOps.has(op))return
 const now=Date.now()
 calls.push(now);while(calls[0]<now-1000)calls.shift()
 if(calls.length>25&&now-burstAt>10000){burstAt=now;note('burst',{count:calls.length,op})}
}
const buttons=new Set('run stop check editor save practice theory code print help history settings comparison dataset next previous player zoom predict'.split(' '))
function control(el){
 if(el.matches('header nav a'))return 'menu'
 if(el.matches('a'))return 'link'
 if(el.matches('summary'))return el.closest('#localContents')?'contents':'details'
 if(el.dataset.tab)return buttons.has(el.dataset.tab)?el.dataset.tab:'practice'
 if(el.matches('[data-step],[data-point]'))return 'model'
 if(el.matches('[data-review],#submit'))return 'check'
 return buttons.has(el.id)?el.id:'command'
}
document.addEventListener('keydown',e=>{interaction();keyboard=true;repeat=e.repeat;action=uid()},true)
document.addEventListener('pointerdown',()=>{interaction();keyboard=repeat=false;action=uid()},true)
document.addEventListener('scroll',interaction,{passive:true,capture:true})
window.addEventListener('popstate',()=>{if(source==='direct')source='back'})
document.addEventListener('click',e=>{
 const el=e.target.closest('button,a,summary,[data-point],.ribbon>*')
 if(!el)return
 action=uid()
 lastControl=control(el)
 if(el.matches('a'))source=el.closest('header nav')?'menu':el.closest('#searchResults,#hits,#dialog')?'search':el.closest('#rail,.outline')?'route':'link'
 if(el.matches('summary'))return // count the state change, not the initiating click
 if(el.matches('[data-v],[data-explain],[data-hint]'))return
 note('click',{control:lastControl,input:e.detail?'pointer':'keyboard',repeat})
},true)
document.addEventListener('toggle',e=>{
 const el=e.target
 if(!modeOk()||!el.matches('details'))return
 const control=el.id==='localContents'?'contents':'details'
 const input=keyboard?'keyboard':'pointer',now=Date.now()
 if(control==='contents'&&series&&series.visit===visit&&series.input===input&&now-series.end<=500){
   series.count++;series.end=now;series.opened=el.open;series.repeat||=repeat
 }else{
   endSeries()
   series=event('toggle',{control,input,repeat,count:1,first_open:el.open,opened:el.open,end:now})
 }
 clearTimeout(timer);timer=setTimeout(endSeries,510)
},true)
document.addEventListener('input',e=>{
 interaction()
 const el=e.target,key=el.dataset?.key||(['step','angle','speed'].includes(el.id)?el.id:null)
 if(!modeOk()||!key||key==='seed'||!el.matches('select,input[type=range]'))return
 action=uid()
 clearTimeout(pending.get(key)?.timer)
 const ev=event('set',{key,value:Number(el.value)})
 pending.set(key,{event:ev,timer:setTimeout(()=>{enqueue(ev);pending.delete(key)},700)})
},true)
window.addEventListener('error',e=>{
 const code=e.message?.startsWith('ResizeObserver loop')?'ResizeObserver':e.error?.name
 note('error',{code:['ResizeObserver','TypeError','RangeError','ReferenceError','Error','SyntaxError'].includes(code)?code:'Unknown'})
})
window.addEventListener('unhandledrejection',e=>{if(!e.reason?.logged)note('error',{code:'UnhandledRejection'})})
document.addEventListener('visibilitychange',()=>{
 account();hidden=document.hidden;note(hidden?'hide':'show')
 if(document.hidden)void flush(true);else void sync()
 tick=performance.now()
})
window.addEventListener('pageshow',e=>{if(e.persisted)enter(location.hash||'#home')})
window.addEventListener('pagehide',()=>{leave();void flush(true)})
window.addEventListener('beforeprint',()=>{account();printing=true;printStart=performance.now();note('print',{opened:true})})
window.addEventListener('afterprint',()=>{account();printing=false;printEnd=performance.now();note('print',{opened:false,ms:Math.round(printEnd-printStart)})})
setInterval(()=>{
 const now=performance.now(),lag=now-tick-1000
 tick=now
 if(lag>2000&&!document.hidden)note('freeze',{ms:Math.round(lag),control:lastControl,printing:printing||printEnd>0&&now-printEnd<1500})
},1000)
try{
 new PerformanceObserver(list=>{for(const t of list.getEntries())if(t.duration>1000)note('longtask',{ms:Math.round(t.duration),control:lastControl,printing:printing||printEnd>0&&t.startTime<=printEnd&&t.startTime+t.duration>=printStart})}).observe({type:'longtask',buffered:true})
}catch{}
setInterval(()=>{if(route&&!document.hidden)note('beat',{visible:true})},30000)
setInterval(()=>{void flush(false,true)},5000)
