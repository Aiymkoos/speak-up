import { plural } from '../format.js'
import { useState, useEffect } from 'react'
import { api, teacherHeaders } from '../api.js'
import { t } from '../strings.js'

function Tasks({ sheet, preview=false, onFinish }) {
  const [values,setValues] = useState(sheet.tasks.map(()=>''))
  const [busy,setBusy] = useState(false)
  const [error,setError] = useState('')
  const done = sheet.correct != null
  async function send(e) {
    e.preventDefault()
    setBusy(true)
    try {
      onFinish(await api('/api/practice/'+sheet.id+'/submit',{method:'POST',body:{answers:values}}))
    } catch {setError('Не удалось сохранить. Проверь соединение и повтори.')}
    finally {setBusy(false)}
  }
  return <form onSubmit={send}>
    {!preview && !done && <p>Исправь фразу или ответь по образцу. В ситуациях учитывается смысл ответа. В грамматике исправь только ошибку, сохрани остальные слова.</p>}
    {sheet.tasks.map((task,i)=><label key={i} className="task-line">
      <small>{i+1} / {sheet.tasks.length} · {t('errors.'+task.category)}</small>
      <b>{task.prompt}</b>
      {done && <span>{sheet.marks[i] ? 'Зачтено' : 'Проверь ответ'} · {sheet.answers[i]}</span>}
      {preview || done ? <span className="solution">Образец · {task.answer}</span> :
      <input className="input" required maxLength={300} lang="en" placeholder="Ответ на английском"
        value={values[i]} onChange={e=>setValues(values.map((v,j)=>i===j?e.target.value:v))}/>}
    </label>)}
    {!preview && !done && <button className="button button--primary" disabled={busy||values.some(v=>!v.trim())}>Проверить и сохранить</button>}
    {error && <p role="alert">{error}</p>}
    {done && <p role="status">Зачтено · {sheet.correct} из {sheet.tasks.length}</p>}
  </form>
}

// Название задания по темам: «Задание учителя · Артикли + Пропуск to be».
const topicsOf = tasks => [...new Set((tasks||[]).map(x=>x.category).filter(Boolean))].map(c=>t('errors.'+c)).join(' + ')

export function Study({sets,onFinish}) {
  if(!sets.length) return null
  return <section className="work card">
    <h2>Мои задания</h2>
    {sets.map(s=><details key={s.id}>
      <summary>{s.personal ? 'Работа над моими ошибками · '+t('errors.'+s.tasks[0].category) : 'Задание от учителя · '+topicsOf(s.tasks)}
      <span>{s.correct == null ? s.tasks.length+' '+plural(s.tasks.length,['вопрос','вопроса','вопросов']) : 'Готово · '+s.correct+'/'+s.tasks.length}</span></summary>
      <Tasks sheet={s} onFinish={onFinish}/>
    </details>)}
  </section>
}

export function Assign({teacher,stats}) {
  const [draft,setDraft]=useState(null)
  const [reports,setReports]=useState([])
  const [busy,setBusy]=useState(false)
  const [message,setMessage]=useState('')
  const headers = {...teacherHeaders(teacher),'X-Class-Code':teacher.class_code}
  useEffect(()=>{
    let active=true
    api('/api/practice/teacher',{headers}).then(data=>{if(active)setReports(data)})
      .catch(()=>{if(active)setMessage('Не удалось получить результаты.')})
    return ()=>{active=false}
  },[stats,draft])
  async function action(path) {
    setBusy(true)
    try {
      const data=await api('/api/practice/'+path,{headers,method:'POST'})
      setDraft(data.published?null:data)
      setMessage(data.published?'Задание доступно классу на главной странице.':'')
    } catch {setMessage('Не удалось выполнить действие. Повтори попытку.')}
    finally {setBusy(false)}
  }
  return <section className="card work no-print">
    <h2>Домашнее задание онлайн</h2>
    <p>Приложение соберёт вопросы по двум самым частым ошибкам класса. Вы посмотрите их с ответами и выдадите классу: ученики увидят задание на главной и сделают его в приложении.</p>
    <button className="button button--primary" disabled={busy||!stats.totals.errors} onClick={()=>action('draft')}>Подготовить ДЗ онлайн</button>
    {!stats.totals.errors && <p>Пока нет ошибок для подбора.</p>}
    {draft && <div>
      <h3>Предпросмотр с ответами</h3>
      <Tasks sheet={draft} preview/>
      <button className="button button--primary" disabled={busy} onClick={()=>action(draft.id+'/publish')}>Выдать классу {teacher.class_name}</button>
      <button className="button" disabled={busy} onClick={()=>setDraft(null)}>Отменить</button>
    </div>}
    {message && <p role="status">{message}</p>}
    {reports.map(r=><details key={r.id}>
      <summary>ДЗ · {(r.topics||[]).map(c=>t('errors.'+c)).join(' + ')||'№'+r.id}<span>Сдали {r.results.length} из {stats.totals.students}</span></summary>
      {r.results.map(row=><p key={row.name}>{row.name} · {row.correct}/{r.total}</p>)}
    </details>)}
  </section>
}
