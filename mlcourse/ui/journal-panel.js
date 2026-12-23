// User-facing controls and summaries for the local JSONL file.
import {esc} from './plots.js'
import {labPages} from './labforms.js'
import {configureJournal,flush,delivery} from './journal.js'
const $=q=>document.querySelector(q)
const modes={full:'Техническая и методическая',technical:'Только техническая',off:'Выключено'}
export function modeChoice(state){
 const selected=state.chosen?state.mode:'full'
 return `<label>Диагностика в служебном журнале<select id="journalMode">${Object.entries(modes).map(([v,t])=>`<option value="${v}" ${v===selected?'selected':''}>${t}</option>`).join('')}</select></label>
 <p class="compact">Техническая диагностика помогает разобрать сбои. Методическая добавляет время работы по разделам, попытки решения задач, ошибки и подсказки. Тексты ответов и программ в журнал не входят. Случайный код связывает запуски одного профиля. Журнал хранится на этом компьютере. Передать его можете только вы. В настройках ⚙ запись можно отключить без потери прогресса.</p>`
}
export function journalPanel(log){
 const {state,runs}=log
 const keys=Object.keys(runs).reverse()
 const preferred=keys.includes(state.run)?state.run:keys[0]
 return `<h3>Служебный журнал · ${Math.ceil(log.bytes/1024)} КБ</h3>
 ${modeChoice(state)}
 <div class="row"><button id="modeApply">Применить режим</button></div>
 <p id="journalStatus" class="compact" role="status">Действующий режим — ${modes[state.mode]}. Старые записи остаются до удаления. Срок хранения до 30 суток, объём до 50 МиБ.</p>
 <details id="journalDetails"><summary>Выбрать период и посмотреть разбор</summary>
 <label>Запуск<select id="journalRun"><option value="">Все запуски</option>${keys.map(k=>`<option value="${k}" ${k===preferred?'selected':''}>${k===state.run?'Этот запуск · ':''}${esc(runs[k])} · ${k.slice(0,8)}</option>`).join('')}</select></label>
 <div class="row"><label>С <input type="datetime-local" id="journalSince"></label><label>По <input type="datetime-local" id="journalUntil"></label></div>
 <p class="compact">Время новых записей в UTC. Для старых записей используется местное время исходного компьютера.</p>
 <div class="row"><label><input id="includeName" type="checkbox"> Добавить имя</label><label><input id="includeEmail" type="checkbox"> Добавить почту</label></div>
 </details>
 <p class="compact">В JSONL входят время, код профиля, запуск, раздел, действия и результаты в пределах выбранного режима. Личные данные добавляются только по вашему выбору. Для передачи самостоятельной работы используйте «Отчёт».</p>
 <div id="journalPreview" aria-live="polite"></div>
 <div class="row"><button id="journalSave" disabled>Скачать журнал</button><button id="journalRefresh">Обновить разбор</button></div>
 <details><summary>Хранение и удаление</summary><p>В исходных файлах старых версий могут быть имена, адреса и пути. Для передачи используйте «Скачать журнал». При удалении журнала учебный прогресс сохраняется.</p>
 <small>${esc(log.folder)}</small><div class="row">${log.canOpen?'<button id="journalFolder">Открыть папку</button>':''}<button id="journalClear">Удалить журнал</button></div></details>`
}

const ratio=(s,k)=>s[k]?`${s[k+'_ok']||0}/${s[k]}`:'нет данных'
const names={calculation:'Вычисления',concept:'Понятия',forecast:'Прогноз',explanation:'Объяснение',transfer:'Перенос',
  python:'Python',probability:'Вероятности',linalg:'Линейная алгебра',diagnostic:'Диагностика',cases:'Задачи',
  comparison:'Сравнение',ok:'успешно',error:'ошибка',cancelled:'остановлено',timeout:'превышено время',
  duplicates:'дубли',conflicts:'конфликты',missing:'пропущенные номера',broken:'повреждённые строки',
  rejected:'неизвестные или некорректные записи',unreadable:'недоступные файлы',
  error_precision:'округление',error_sign:'знак',error_method:'возможная ошибка в методе',error_wrong:'другие',
  error_shape:'форма массива',error_syntax:'синтаксис',error_runtime:'выполнение',error_type:'тип',error_value:'значение'}
const title=key=>key.split(' · ').map(k=>esc(names[k]||k)).join(' · ')
const sectionTime=s=>Object.entries(s.study_ms).sort(([a],[b])=>a.localeCompare(b)).map(([unit,ms])=>{
 const names=unit.startsWith('P.')?[labPages.theory,labPages.tasks]:['Теория','Практика']
 const seconds=n=>n?(n<1000?'менее 1 с':Math.round(n/1000)+' с'):'—'
 return '<p><b>'+esc(unit)+'</b> · '+names[0]+' '+seconds(ms.theory)+' · '+names[1]+' '+seconds(ms.tasks)+'</p>'
}).join('')
const learning=s=>`<p>Показаны успешные проверки из числа оценённых. Отсутствие результата не означает ошибку. Использование подсказки само по себе не доказывает её эффект.</p>
 ${Object.entries(s.skills).map(([key,v])=>`<p><b>${title(key)}</b><br>Верно ${v.graded?v.correct+'/'+v.graded:'нет данных'} · первая самостоятельная ${ratio(v,'independent')} · с помощью ${ratio(v,'assisted')} · перенос ${ratio(v,'transfer')}. Обращений за помощью по разным заданиям — ${v.helped||0}. Начато дополнительных ${v.optional_started||0}, без проверки обязательных ${v.ungraded||0}, пропущено ${v.skipped||0}, некорректный ввод ${v.invalid||0}, технических сбоев ${v.technical||0}.<br>Категории ошибок · ${stat(Object.fromEntries(Object.entries(v).filter(([k])=>k.startsWith('error_'))))}.</p>`).join('')||'<p>Оценённых попыток в выбранных записях нет.</p>'}
 <p>Прогнозов без объяснения — ${s.unexplained}.</p>
 <h4>Время работы по разделам</h4>
 <p>Приблизительная оценка по действиям в активной вкладке. После минуты бездействия отсчёт приостанавливается. Ожидание Python исключено. Прочерк означает, что записей нет.</p>
 ${sectionTime(s)||'<p>Нет записей о времени работы.</p>'}`
const stat=o=>Object.entries(o).map(([k,v])=>`${title(k)} — ${v}`).join(', ')||'нет данных'
const tech=s=>`<p>Запросы API · ${stat(s.api)}<br>Запуски Python · ${stat(s.python)}</p>
 <p>Недавнее взаимодействие в завершённых посещениях · ${Math.round(s.active_ms/1000)} с. В фоне · ${Math.round(s.background_ms/1000)} с. Эти интервалы не измеряют усвоение материала.</p>
 <p>Открытые разделы · ${s.open.map(r=>esc(r.route)).join(', ')||'нет'}.</p>
 <p>События с признаками сбоя · ${stat(s.incidents)}. Несколько уведомлений могут относиться к одному случаю. Печать также может приостановить страницу.</p>
 <p>Последние операции от 500 мс · ${s.slow.map(r=>esc([r.unit,r.op||r.kind,r.ms+' мс'].join(' '))).join(', ')||'нет'}.</p>`

export function mountJournal(log,{api,download,uiPrompt,toast}){
 const host=$('#journalPreview'),save=$('#journalSave')
 const call=body=>api('journal',body)
 let epoch=0
 configureJournal(log.state)
 const filter=()=>({run:$('#journalRun').value,since:$('#journalSince').value,until:$('#journalUntil').value,name:$('#includeName').checked,email:$('#includeEmail').checked})
 function preview(s,d){
   host.innerHTML=`<p><b>${s.total} событий</b> · ${esc(s.first||'—')} … ${esc(s.last||'—')}<br>
   В старом формате — ${s.legacy}. Для строк без кода профиль неизвестен.</p>
   <p class="compact">Эта вкладка · подтверждено ${d.confirmed}, в очереди ${d.pending}, потери ${d.overflow+d.rejected}, исключено настройками ${d.filtered}. Ошибок записи ${s.losses.write||0}. Без отметки завершения ${s.unclosed_runs.length} запусков, в том числе возможен текущий. Полнота других вкладок неизвестна.</p>
   <details><summary>Состав и качество данных</summary><p>${stat(s.counts)}</p><p>Пропуски и повторы · ${stat(s.quality)}</p></details>
   <details><summary>Технический разбор</summary>${tech(s)}</details>
   <details><summary>Методический разбор</summary>${learning(s)}</details>`
 }
 async function refresh(exporting=false){
   const current=++epoch
   const params=filter()
   save.disabled=true
   try{
     if(params.since&&params.until&&params.since>params.until)throw Error('Проверьте начало и конец периода.')
     await flush()
     const result=await call({action:exporting?'export':'preview',delivery:delivery(),...params})
     if(!host.isConnected||current!==epoch)return
     preview(result.summary,delivery())
     if(exporting)download('MLCourse-журнал.jsonl',result.text,'application/x-ndjson')
     save.disabled=false
   }catch(e){if(host.isConnected&&current===epoch)host.textContent='Не удалось подготовить журнал. '+e.message}
 }
 save.onclick=()=>refresh(true)
 $('#journalRefresh').onclick=()=>refresh()
 $('#journalDetails').onchange=()=>refresh()
 $('#journalFolder')?.addEventListener('click',()=>call({action:'folder'}))
 $('#modeApply').onclick=async()=>{
   try{
     const result=await call({action:'configure',mode:$('#journalMode').value,epoch:log.state.epoch})
     configureJournal(result,true);log.state=result
     $('#journalMode').value=result.mode
     $('#journalStatus').textContent='Применено · '+modes[result.mode]+'. Старые записи остаются до удаления, максимум 30 суток и 50 МиБ.'
     await refresh()
   }catch(e){toast(e.message)}
 }
 $('#journalClear').onclick=async()=>{
   const word=await uiPrompt('Удалить служебный журнал','Для удаления всех локальных JSONL курса введите ЖУРНАЛ. Прогресс и ответы сохранятся.','',v=>v==='ЖУРНАЛ'?'':'Введите ЖУРНАЛ','Удалить')
   if(word==='ЖУРНАЛ'){
     try{configureJournal(await call({action:'clear',confirm:word}),true);toast('Служебный журнал удалён.')}
     catch{toast('Не все файлы журнала удалось удалить.')}
   }
 }
 void refresh()
}
