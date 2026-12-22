import { plural } from '../format.js'
import { shortDate } from './Overview.jsx'
import { useState, useEffect } from 'react'
import { api, teacherHeaders } from '../api.js'
import { errorText, t } from '../strings.js'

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
  // Сначала несданное от учителя, потом работа над ошибками, сданное внизу.
  const rank = s => s.correct != null ? 2 : s.personal ? 1 : 0
  const ordered = [...sets].sort((a,b)=>rank(a)-rank(b))
  return <section className="work card">
    <h2>Мои задания</h2>
    {ordered.map(s=><details key={s.id} data-from={!s.personal && s.correct==null ? 'teacher' : undefined}>
      <summary>{s.personal ? 'Работа над моими ошибками · '+t('errors.'+s.tasks[0].category) : 'Задание от учителя · '+topicsOf(s.tasks)}
      <span className={s.late ? 'late' : undefined}>{s.correct == null ? (s.late ? 'Срок прошёл, но сдать можно' : s.due ? 'Сдать до '+shortDate(s.due) : s.tasks.length+' '+plural(s.tasks.length,['вопрос','вопроса','вопросов'])) : 'Готово · '+s.correct+'/'+s.tasks.length}</span></summary>
      <Tasks sheet={s} onFinish={onFinish}/>
    </details>)}
  </section>
}

const TOPICS = ['articles','missing_be','tense','word_order','third_person_s','question_form','prepositions','literal_translation','vocabulary','context']
const today = () => new Date(Date.now()+5*3600e3).toISOString().slice(0,10)

export function Assign({teacher,stats,plan,onStudent}) {
  const [draft,setDraft]=useState(null)
  const [reports,setReports]=useState([])
  const [busy,setBusy]=useState(false)
  const [message,setMessage]=useState('')
  const [category,setCategory]=useState(plan?.category || '')
  const [picked,setPicked]=useState(plan?.ids || [])
  const [due,setDue]=useState('')
  const headers = {...teacherHeaders(teacher),'X-Class-Code':teacher.class_code}
  useEffect(()=>{
    let active=true
    api('/api/practice/teacher',{headers}).then(data=>{if(active)setReports(data)})
      .catch(()=>{if(active)setMessage('Не удалось получить результаты.')})
    return ()=>{active=false}
  },[stats,draft])
  async function action(path,body) {
    setBusy(true)
    setMessage('')
    try {
      const data=await api('/api/practice/'+path,{headers,method:'POST',body})
      setDraft(data.published?null:data)
      setMessage(data.published?'Задание выдано. Ученики увидят его на главной.':'')
    } catch(err) {setMessage(errorText(err.code))}
    finally {setBusy(false)}
  }
  const toggle = id => setPicked(picked.includes(id)?picked.filter(x=>x!==id):[...picked,id])
  const who = picked.length ? stats.students.filter(s=>picked.includes(s.id)).map(s=>s.name).join(', ') : ''
  return <>
  <section className="card work no-print">
    <h2>Новое задание</h2>
    <p>Вопросы собираются по ошибкам учеников. Сначала вы увидите их с ответами, потом выдадите.</p>
    <div className="assign">
      <label className="field"><span className="field__label">Тема</span>
        <select className="input" value={category} onChange={e=>{setCategory(e.target.value);setDraft(null)}}>
          <option value="">Самые частые ошибки</option>
          {TOPICS.map(c=><option key={c} value={c}>{t('errors.'+c)}</option>)}
        </select></label>
      <label className="field"><span className="field__label">Сдать до</span>
        <input className="input" type="date" min={today()} value={due} onChange={e=>setDue(e.target.value)}/></label>
    </div>
    <details className="assign__who" open={picked.length>0}>
      <summary>Кому: {picked.length ? <b translate="no">{who}</b> : <b>всему классу</b>}</summary>
      <div className="picks">
        {stats.students.map(s=><button key={s.id} type="button" translate="no" aria-pressed={picked.includes(s.id)} className={picked.includes(s.id)?'pick pick--on':'pick'} onClick={()=>{toggle(s.id);setDraft(null)}}>{s.name}</button>)}
      </div>
      {picked.length>0 && <button type="button" className="link-button" onClick={()=>{setPicked([]);setDraft(null)}}>Выбрать весь класс</button>}
    </details>
    {!draft && <button className="button button--primary" disabled={busy||!stats.students.length||(!category&&!stats.totals.errors)}
      onClick={()=>action('draft',{category:category||null,student_ids:picked})}>{busy?'Собираю…':'Собрать задание'}</button>}
    {!category && !stats.totals.errors && <p className="muted small">Ошибок пока нет, поэтому выберите тему сами.</p>}
    {draft && <div>
      <h3>Предпросмотр с ответами</h3>
      <Tasks sheet={draft} preview/>
      <div className="form-actions">
        <button className="button button--primary" disabled={busy} onClick={()=>action(draft.id+'/publish',{due:due||null,student_ids:picked})}>{picked.length ? 'Выдать выбранным' : 'Выдать всему классу'}</button>
        <button className="button" disabled={busy} onClick={()=>setDraft(null)}>Отменить</button>
      </div>
    </div>}
    {message && <p role="status">{message}</p>}
  </section>
  <section className="card work no-print">
    <h2>Выданные задания</h2>
    {reports.length===0 && <p className="muted">Пока ничего не выдано.</p>}
    {reports.map(r=><details key={r.id}>
      <summary><b>{(r.topics||[]).map(c=>t('errors.'+c)).join(' + ')||'Задание №'+r.id}</b>
        <span className={r.overdue && r.waiting.length ? 'late' : undefined}>{r.due && <>{r.overdue ? 'срок был '+shortDate(r.due) : 'до '+shortDate(r.due)} · </>}<span>Сдали {r.results.length} из {r.assigned}</span></span></summary>
      {r.waiting.length>0 && <div className="handed"><b>Не сдали</b><div className="picks">{r.waiting.map(s=><button key={s.id} type="button" className="pick" translate="no" onClick={()=>onStudent(s.id)}>{s.name}</button>)}</div></div>}
      {r.results.length>0 && <div className="handed"><b>Сдали</b><ul>{r.results.map(row=><li key={row.id}><span translate="no">{row.name}</span><span>{row.correct}/{r.total}{row.late && <small className="late"> позже срока</small>}</span></li>)}</ul></div>}
    </details>)}
  </section>
  </>
}
