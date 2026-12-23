// An explicit click is the only event that starts a check. Keep both ordinary
// anchors usable if popups are blocked, the server stops or the network is down.
export function readingLink(key, source, esc) {
 const label = esc(source.section)
 const search=esc(source.document||source.section)
 return '<span class="readingLink"><a href="'+esc(source.url)+'" target="_blank" rel="noopener noreferrer" data-reference="'+esc(key)+'">'+label+'</a>'+
   '<span class="sourceOptions" hidden><span role="status"></span> '+
   '<span class="sourceHint">На общей странице найдите «'+search+'».</span> '+
   '<a href="'+esc(source.url)+'" target="_blank" rel="noopener noreferrer">Открыть раздел</a> · '+
   '<a href="'+esc(source.general)+'" target="_blank" rel="noopener noreferrer">Общая страница источника</a></span></span>'
}

function prepare(win, anchor, options) {
 const doc=win.document
 win.opener=null
 doc.documentElement.lang='ru'
 doc.title='Учебный источник · ML Course'
 const policy=doc.createElement('meta')
 policy.name='referrer'
 policy.content='no-referrer'
 doc.head.append(policy)
 const main=doc.createElement('main')
 main.style.cssText='max-width:44rem;margin:10vh auto;padding:1.5rem;font:18px/1.6 system-ui;color:#183337'
 const heading=doc.createElement('h2')
 heading.textContent=anchor.textContent
 const status=doc.createElement('p')
 status.setAttribute('role','status')
 status.textContent='Проверяем доступность раздела…'
 const links=options.cloneNode(true)
 links.hidden=false
 links.querySelector('[role=status]').remove()
 for(const a of links.querySelectorAll('a'))a.target='_self'
 main.append(heading,status,links)
 doc.body.replaceChildren(main)
 return {doc,status,links}
}

export function enableSources() {
 document.addEventListener('click',async e=>{
   const a=e.target.closest('a[data-reference]')
   if(!a||e.defaultPrevented||e.button!==0||e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return
   e.preventDefault()
   const options=a.nextElementSibling
   const notify=text=>{
     options.querySelector('[role=status]').textContent=text
     options.hidden=false
   }
   if(a.dataset.checking)return
   // Reuse the initial document. Explicit about:blank can replace it after
   // prepare() and erase the chooser in Firefox.
   const win=window.open('','_blank')
   if(!win){notify('Новая вкладка заблокирована. Выберите ссылку.');return}
   const {doc,status,links}=prepare(win,a,options)
   const controller=new AbortController()
   const deadline=performance.now()+1000
   let finished=false
   a.dataset.checking='1'
   function finish(message){
     if(finished)return
     finished=true
     clearTimeout(timer)
     delete a.dataset.checking
     controller.abort()
     if(message){
       status.textContent=message
       notify(message)
     }
   }
   const uncertain='Проверить раздел не удалось. Выберите ссылку.'
   const timer=setTimeout(()=>finish(uncertain),1000)
   links.addEventListener('click',()=>finish(),{once:true})
   win.addEventListener('pagehide',()=>finish(),{once:true})
   try {
     const res=await fetch('/api/resolve_link',{method:'POST',signal:controller.signal,
       headers:{'Content-Type':'application/json','X-MLCourse':document.querySelector('meta[name=session]').content},
       body:JSON.stringify({key:a.dataset.reference})})
     const {action}=await res.json()
     if(finished||win.closed||win.document!==doc)return
     if(performance.now()>=deadline||!['exact','general'].includes(action)){finish(uncertain);return}
     finish()
     if(action==='general')notify('Раздел недоступен. Открыта общая страница. Можно повторить прямой переход.')
     const link=links.querySelectorAll('a')[action==='general'?1:0]
     link.click()
   } catch {finish(uncertain)}
   finally {finish()}
 })
}
