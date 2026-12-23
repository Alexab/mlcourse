import {esc} from './plots.js'

// Build one projection for preview, printing and both downloads. Never forward
// the raw event stream or execution proof (which includes program output).
const pick=(item,names)=>Object.fromEntries(names.split(' ').filter(k=>Object.hasOwn(item,k)).map(k=>[k,item[k]]))
export function selectReport(raw,opt,include){
 const attempts=raw.attempts.filter(a=>a.archived?opt.extra:include(a.unit)).map(a=>{
   const row=pick(a,'unit id revision created phase hints seed title topic accepted_job accepted_hash test_version archived prepCounts')
   if(opt.notes)row.note=a.note
   if(opt.code&&a.code!=null)row.code=a.code
   if(a.exercises)row.exercises=a.exercises.map(q=>pick(q,'id title required variant revision accepted_job hash attempted archived'+(opt.code?' code':'')))
   const answers=Object.fromEntries(Object.entries(a.answers||{}).filter(([k])=>k==='summary'?opt.notes:opt.answers))
   if(Object.keys(answers).length)row.answers=answers
   return row
 })
 const progress=Object.fromEntries(Object.entries(raw.progress).filter(([id])=>include(id)))
 const pins=raw.pins.filter(p=>opt.draw&&(p.archived?opt.extra:include(p.unit))).map(p=>
    pick(p,'id unit state metrics created topic engine archived'+(opt.notes?' label':'')))
 const selected={progress,attempts,pins,date:new Date().toISOString()}
 if(opt.profile&&raw.profile)selected.profile=pick(raw.profile,'name email')
 if(opt.cases)selected.caseRuns=(raw.caseRuns||[]).map(r=>pick(r,'id created type name kind split params metrics verdict'+(opt.answers?' answers':'')))
 if(opt.diagnostic&&raw.diagnostic)selected.diagnostic={...pick(raw.diagnostic,'id created score total recommended breakdown completed'+(opt.answers?' answers':'')),answered:Object.keys(raw.diagnostic.answers||{}).length}
 return selected
}

export function shownAnswers(row){
 const items=Object.entries(row?.answers||{}).filter(([key])=>key!=='summary')
 if(!items.length)return ''
 return '<div class="reportAnswers"><strong>Ответы</strong><ul>'+items.map(([k,v])=>{
   const choice=/^c\d+$/.test(k)
   const name=choice?'Вопрос '+(Number(k.slice(1))+1):/^\d+$/.test(k)?'Задание '+(Number(k)+1):k
   const value=choice&&/^\d+$/.test(String(v))?'вариант '+(Number(v)+1):typeof v==='object'?JSON.stringify(v):String(v)
   return '<li>'+esc(name)+' — '+esc(value)+'</li>'
 }).join('')+'</ul></div>'
}

export function composition(data,opt){
 const parts=['номера попыток и вариантов, даты, редакции заданий, уровни подсказок и идентификаторы проверенных запусков']
 if(data.pins.length)parts.push('состояния моделей и показатели для '+data.pins.length+' снимков')
 if(data.caseRuns?.length)parts.push('разбиения, параметры и результаты инженерных задач')
 if(data.diagnostic)parts.push('результаты по разделам входной диагностики')
 if(opt.answers)parts.push('ответы выбранных разделов с исходными индексами от нуля')
 if(opt.notes)parts.push('наблюдения, поля лабораторных и названия сохранённых снимков')
 if(opt.code)parts.push('тексты программ')
 if(data.profile)parts.push('имя и указанный адрес почты')
 return 'В JSON войдут прогресс, '+parts.join(', ')+'. Графики в JSON сохраняются как данные. Журнал действий и консольный вывод в отчёт не входят.'
}
