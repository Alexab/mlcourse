import {esc,table} from './plots.js'

export const labPages={theory:'Задание',tasks:'Код и отчёт'}

export function readLabSummary(){
 const grid=document.querySelector('#labReportSection [data-version]')
 if(!grid)return null
 const summary={_version:Number(grid.dataset.version)}
 for(const field of grid.querySelectorAll('input[data-field]'))summary[field.dataset.field]=field.value.trim()
 return summary
}

export function summaryBlock(summary,form){
 if(!summary||typeof summary!=='object')return ''
 const labels={dataset:'Данные',metric:'Метрика',value:'Значение',baseline:'Ориентир'}
 for(const f of form?.fields||[])labels[f.key]=f.label
 const rows=Object.entries(summary).filter(([k,v])=>k!=='_version'&&v!=null&&v!=='').map(([k,v])=>[labels[k]||k,String(v)])
 return rows.length?'<p class="compact">'+(summary._version?'Сведения об эксперименте со слов студента':'Сводка прежней версии')+'</p>'+table(['Поле отчёта','Значение'],rows):''
}

export function labForm(form,attempt){
 const summary=attempt.answers?.summary||{}
 const fields=form.fields.map(f=>{
   const id='lab-'+f.key
   const mode=f.kind==='integer'?'numeric':f.kind==='text'?'text':'decimal'
   const bounds=f.kind==='positive'?'больше 0':f.low!=null&&f.high!=null?'от '+f.low+' до '+f.high:
     f.low!=null?'от '+f.low:f.high!=null?'до '+f.high:''
   const help=f.optional?'если определён':bounds
   return `<label for="${id}">${esc(f.label)}${help?' ('+esc(help)+')':''}
      <input id="${id}" data-field="${f.key}" inputmode="${mode}" ${f.optional?'':'required'} maxlength="300"
       aria-describedby="${id}-error" placeholder="${esc(f.example)}" value="${esc(summary[f.key]??'')}">
      <small id="${id}-error" role="status"></small></label>`
 }).join('')
 return `<section class="labReport" id="labReportSection"><h3>Отчёт по лабораторной</h3>
 <p id="labStatus" class="feedback">${attempt.phase>=3?'✓ Функция проверена и отчёт сохранён.':attempt.phase>=2?'✓ Функция проверена. Заполните результаты и выводы.':'Сначала проверьте функцию кнопкой «Проверить функцию».'}</p>
 <p class="compact">Проверка функции относится к контрольным примерам. Введите результаты своего эксперимента. Курс проверит заполнение и согласованность полей. Черновик можно сохранить в любой момент.</p>
 ${!summary._version?summaryBlock(summary,form):''}
 <div class="labMetricsGrid" data-version="${form.version}">${fields}</div>
 <label for="note"><strong>Наблюдения и выводы</strong> <span id="labNoteCount" class="labCounter">0 / 50 знаков</span></label>
 <p>${esc(form.prompt)}</p>
 <textarea maxlength="6000" id="note" rows="5" aria-label="Наблюдения и выводы"></textarea>
 <div class="row"><button id="writeNote">Сохранить черновик</button><button class="primary" id="labSubmit">Завершить лабораторную</button></div>
 <p id="labOutcome" role="status"></p></section>`
}

function errorField(field,reason=''){
 const el=document.getElementById('lab-'+field.key)
 el.setCustomValidity(reason)
 el.setAttribute('aria-invalid',String(!!reason))
 document.getElementById(el.id+'-error').textContent=reason
 if(reason)el.focus()
}

export function restoreLabDraft(summary,form){
 if(!form||!summary)return
 if(summary._version!==form.version){
   const grid=document.querySelector('#labReportSection [data-version]')
   if(grid)grid.insertAdjacentHTML('beforebegin','<details><summary>Черновик прежней версии</summary>'+summaryBlock(summary,form)+'</details>')
   return
 }
 for(const f of form.fields){
    const el=document.getElementById('lab-'+f.key)
    if(el&&summary[f.key]!=null)el.value=summary[f.key]
 }
}

export function validateLab(form,summary,serverMessage=''){
 for(const f of form.fields)errorField(f)
 for(const f of form.fields){
   const v=summary[f.key]
   let reason=''
   if(serverMessage){
      if(serverMessage.startsWith(f.label+' — '))reason=serverMessage.slice(f.label.length+3)
   }else if(!v&&!f.optional)reason='Заполните поле.'
   else if(v&&f.kind!=='text'){
     const x=Number(v.replace(',','.').replace('−','-'))
     if(!Number.isFinite(x))reason='Введите число без единиц измерения.'
     else if(f.kind==='integer'&&!Number.isSafeInteger(x))reason='Нужно целое число.'
     else if(f.kind==='positive'&&x<=0)reason='Значение должно быть положительным.'
     else if(f.low!=null&&x<f.low)reason='Минимум '+f.low+'.'
     else if(f.high!=null&&x>f.high)reason='Максимум '+f.high+'.'
   }
   if(reason){errorField(f,reason);return f.label+' — '+reason}
 }
 return serverMessage
}
