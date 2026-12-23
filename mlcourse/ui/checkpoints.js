// Optional checks next to examples. They never award credit or change a saved attempt.
import {esc} from './plots.js'

const checks={
 '01.01':['Дополните условие «pulse > 95 … hb < 120». Какое слово даст +1 только при выполнении обоих условий?', 'and',
   'Проверьте точку (95, 119). Первое сравнение ложно из-за строгого знака >. С and ответ будет −1, с or получился бы +1.',
   'Сравните and и or на точке (95, 119). Достаточно ли одного низкого значения гемоглобина?'],
 '01.02':['Сколько расстояний получится до последнего усреднения в примере с тремя строками?',3,
   'Центр один, а расстояние до него есть у каждой строки. После усреднения останется одно число.',
   'По оси 1 сворачиваются столбцы одной строки. Посчитайте строки.'],
 '01.03':['Сколько ложных тревог останется в примере с тремя оценками после замены >= на >?',0,
   'Оценка 0,5 теперь не проходит порог. Оценка 0,8 по-прежнему даёт верное положительное решение.',
   'Рассмотрите отдельно оценку на самом пороге. Какова её истинная метка?'],
 '01.04':['Для ошибок −3, 0, 3 найдите разность между средним квадратом и квадратом среднего.',6,
   'Среднее квадратов равно (9 + 0 + 9) / 3. Среднее со знаком равно нулю, его квадрат тоже ноль.',
   'В первом случае возведите в квадрат каждое число. Во втором сначала сложите числа со знаком.'],
 '01.08':['Какой станет доля совпадений при пределе 1,5 м на четырёх записях программы?',0.75,
   'Для расстояния 1,4 м робот остановится вопреки команде. Три остальные команды совпадут.',
   'Сравните каждое расстояние с 1,5 и сверьте ответ с командой оператора. Разделите число совпадений на 4.'],
 '02.02':['У ближайшего соседа расстояние 1. Каков его вес до нормировки по формуле из программы?',0.5,
   'Подстановка даёт 1 / (1 + 1). Для доли голосов понадобится и сумма весов всех выбранных соседей.',
   'В знаменателе к расстоянию прибавляется единица.']
}

export function attachCheck(unit,host){
 const check=checks[unit]
 if(!host||!check)return
 const [prompt,target,success,retry]=check
 const block=document.createElement('div')
 block.className='note checkpoint'
 block.innerHTML='<strong>Проверка примера · по желанию</strong><p id="quickPrompt">'+esc(prompt)+'</p>'+
   '<div class="row"><input aria-labelledby="quickPrompt" maxlength="24" placeholder="'+
   (typeof target==='string'?'Слово Python':'Число')+'"><button type="button">Сверить</button></div><p role="status"></p>'
 const field=block.querySelector('input'),out=block.querySelector('[role=status]')
 const submit=()=>{
   const value=field.value.trim().replace(',','.')
   const ok=typeof target==='string'?value===target:/^[+-]?(?:\d+\.?\d*|\.\d+)$/.test(value)&&Number(value)===target
   out.className='feedback'+(ok?'':' bad')
   out.textContent=ok?'✓ Верно. '+success:value?retry:'Введите свой ответ.'
 }
 field.oninput=()=>{out.textContent=''}
 field.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();submit()}}
 block.querySelector('button').onclick=submit
 host.append(block)
}
