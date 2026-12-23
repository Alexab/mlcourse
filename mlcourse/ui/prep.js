import {esc} from './plots.js'

const $=q=>document.querySelector(q)

export function prepStatus(counts){
 if(!counts)return ''
 return `${counts.required} из 2 · дополнительно ${counts.bonus?'✓':counts.tried?'есть попытка':'по желанию'}`
}
export function exerciseBlock(a){
 if(!a.exercises?.length)return ''
 return `<h4>Задачи Python · ${prepStatus(a.prepCounts)}</h4>${a.exercises.map(q=>
   `<details><summary>${esc(q.title)} · ${q.required?'обязательная':'дополнительная'} · вариант ${q.variant} · ${q.accepted_job?'зачтено':q.attempted?'есть попытка':'без проверки'}${q.archived?' · прежняя редакция':''}</summary>
    <p>Редакция ${esc(q.revision)}${q.accepted_job?' · Проверенный запуск '+esc(q.accepted_job):''}</p>
    ${q.code?`<pre class="script">${esc(q.code)}</pre>`:''}</details>`).join('')}`
}
export function prepPractice(c){
 return `<section class="prepPractice">
 <h2>Две задачи для зачёта занятия</h2>
 <p>Модуль 00 можно пропустить. Здесь для зачёта нужны две разные обязательные задачи в любом порядке. Успех на новом варианте той же задачи не заменяет вторую. Вопросы и запись наблюдений добровольны.</p>
 <details><summary>Пример из занятия · запустить и разобрать</summary>
 <p>${esc(c.unit.reading.python)}</p><pre class="script">${esc(c.prep.example)}</pre>
 <button id="prepDemo">Запустить пример</button><pre class="script" id="sampleOutput" role="status" hidden></pre></details>
 <p id="prepCount" role="status"></p><div id="prepList" class="row"></div>
 <div id="prepTask"></div>
 <div id="pythonBox"></div></section>`
}

export function exercise(c){
 return c.prep.exercises.find(q=>q.slot===c.prep.slot)
}
export function prepFeedback(c){
 const q=exercise(c),status=$('#prepStatus')
 if(!status)return
 const accepted=q.accepted_job&&q.hash===c.source.hash&&!c.dirty
 status.textContent=accepted?'Текущая программа проверена.':(q.credited?'Задача зачтена ранее. ':'')+'Текущая программа ещё не проверена.'
}

export function setupPrep(c, handlers){
 const {call,flushDraft,update,confirm:uiConfirm,progress,run,counts,display,clear}=handlers
 const area=$('#source')
 const cache=new Map()
 function list(){
   const totals=c.prep.exercises
   const required=totals.filter(q=>q.required&&q.credited).length
   const bonus=totals.find(q=>!q.required)
   $('#prepCount').textContent=prepStatus({required,bonus:bonus.credited,tried:bonus.attempted})
   $('#prepList').innerHTML=totals.map((q,i)=>`<button data-exercise="${q.id}" aria-pressed="${q.slot===c.prep.slot}" class="${q.slot===c.prep.slot?'primary':''}">${q.credited?'✓ ':''}${q.required?i+1+'. ':'По желанию · '}${esc(q.title)}</button>`).join('')
   for(const b of $('#prepList').querySelectorAll('button'))b.onclick=()=>select(b.dataset.exercise)
 }
 function detail(){
   const q=exercise(c)
   $('#prepTask').innerHTML=`<h3>${esc(q.title)} · вариант ${q.variant}</h3>
   <p>${esc(q.purpose)}</p><p><strong>Для примера в редакторе ожидается</strong> ${esc(q.expected)}.</p>
   <p class="compact">Измените функцию <code>solve</code>. Кнопка «Запустить» покажет результат на примере. «Проверить задачу» вызовет функцию на других данных.</p>
   <div class="row"><button id="prepHint" aria-expanded="false">Подсказка</button>
   <button id="prepNew">Новый вариант этой задачи</button>
   <button id="prepRestore">Вернуть шаблон</button>
   ${c.prep.history?'<button id="prepHistory">Прежние программы</button>':''}</div>
   <p class="note" id="prepTip" hidden>${esc(q.hint)}</p>
   <p id="prepStatus" role="status"></p>`
   $('#prepHint').onclick=()=>{
      const tip=$('#prepTip')
      tip.hidden=!tip.hidden
      $('#prepHint').setAttribute('aria-expanded',String(!tip.hidden))
      if(!tip.hidden)call('prep',{item:q.id,slot:q.slot,action:'hint'},c)
   }
   $('#prepNew').onclick=async()=>{
      if(await uiConfirm('Другие исходные данные','Открыть новый вариант только этой задачи? Принятое решение останется в отчёте. Ваши файлы и черновики сохранятся.','Открыть'))await select(q.id,true)
   }
   $('#prepRestore').onclick=async()=>{
     if(area.disabled||!await uiConfirm('Вернуть шаблон','Заменить текущий текст исходным шаблоном этой задачи?','Заменить'))return
     if(c.prep.slot!==q.slot)return
     area.value=q.template
     area.dispatchEvent(new Event('input',{bubbles:true}))
   }
   if($('#prepHistory'))$('#prepHistory').onclick=async()=>{
      const {records}=await call('prep',{action:'history'},c)
      if(!handlers.active())return
      handlers.modal('Прежние программы',records.length?
        '<p>Здесь можно скопировать код из предыдущих вариантов и редакций занятия. Текущий текст не изменится.</p>'+
        records.map(row=>`<details><summary>${esc(row.title)}</summary><pre class="script">${esc(row.text)}</pre></details>`).join(''):
        '<p>В предыдущих вариантах нет сохранённых программ.</p>')
   }
   prepFeedback(c)
 }
 async function select(item,renew=false){
   if(c.prepChanging||!renew&&exercise(c).id===item)return
   c.prepChanging=true
   try{
     if(!await flushDraft(c))return
     const slot=c.prep.slot
     const {prep,source}=await call('prep',{item,action:renew?'new':'select',slot},c)
     if(!handlers.active())return
     if(c.pending&&!await flushDraft(c))return
     prep.example=c.prep.example
     c.prep=prep;c.source=source
     const saved=c.draft?.editors?.[prep.slot]
     area.value=source.text
     if(saved&&saved.base===source.hash)area.value=saved.text
     else if(saved&&saved.text!==source.text){
       c.conflict={draft:{editor:source.text},file:true}
       c.pending=c.draft
       handlers.conflict()
     }
     update();c.pyEditor.refresh();c.pyEditor.setErrorLine(null)
     clear();list();detail()
     if(cache.has(prep.slot))display(cache.get(prep.slot))
     $('#prepList button[aria-pressed=true]').focus({preventScroll:true})
   }finally{c.prepChanging=false}
 }
 $('#prepDemo').onclick=()=>run(false,true)
 list();detail()
 c.prepFinish=async(job,slot,example)=>{
    if(example){
       const log=$('#sampleOutput')
       log.hidden=false;log.textContent=job.output
       return
    }
    cache.set(slot,job)
    if(job.checking){
      const res=await call('prep',{item:exercise(c).id,action:'refresh'},c)
      if(!handlers.active())return
      if(res.exercises.some(q=>q.slot===c.prep.slot))c.prep.exercises=res.exercises
      counts(res.counts);progress(c,res.progress);list();prepFeedback(c)
    }
    if(slot===c.prep.slot)display(job)
 }
}
