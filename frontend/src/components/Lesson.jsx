import { useEffect, useState } from 'react'
import { api, teacherHeaders } from '../api.js'
import { tabStorage } from '../session.js'
import { go } from '../router.js'
import { speak, ttsSupported } from '../speech.js'
import { errorText } from '../strings.js'

function Words({ words }) {
  return (
    <div className="lesson__words">
      {words.map((w) => (
        <button key={w.en} type="button" className="lesson__word" onClick={() => speak(w.en, 0.8)} disabled={!ttsSupported} title="Послушать">
          <b lang="en">{w.en}</b>
          <span>{w.ru}</span>
        </button>
      ))}
    </div>
  )
}

// Учитель выбирает параллель и раздел: ученики видят лексику, диалог по теме и ситуации урока первыми.
export function PlanPicker({ teacher }) {
  const [catalog, setCatalog] = useState([])
  const [grade, setGrade] = useState(null)
  const [unitId, setUnitId] = useState('')
  const [current, setCurrent] = useState(null)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const headers = { ...teacherHeaders(teacher), 'X-Class-Code': teacher.class_code }

  useEffect(() => {
    api('/api/curriculum').then(setCatalog).catch(() => setMessage('Не удалось загрузить темы.'))
    api('/api/teacher/plan', { headers }).then((plan) => {
      setCurrent(plan.unit)
      // Раздел ещё не выбран: открываем параллель из названия класса.
      const guess = Number(/\d+/.exec(teacher.class_name || '')?.[0])
      if (!plan.grade && guess >= 5 && guess <= 9) setGrade(guess)
      if (plan.grade) {
        setGrade(plan.grade)
        setUnitId(plan.unit?.id || '')
      }
    }).catch(() => {})
  }, [teacher.class_code])

  const units = catalog.find((g) => g.grade === grade)?.units || []

  const save = async () => {
    setBusy(true)
    setMessage('')
    try {
      const plan = await api('/api/teacher/plan', { method: 'POST', headers, body: { grade, unit: unitId } })
      setCurrent(plan.unit)
      setMessage('Сохранено. Ученики увидят тему на главной.')
    } catch (err) {
      setMessage(errorText(err.code))
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="card work lesson-plan no-print">
      <h2>Тема урока</h2>
      <p>Выберите параллель и раздел, который сейчас проходит класс. Диалоги, быстрые ответы и лексика подстроятся под тему. Названия разделов в вашем УМК могут отличаться, выберите ближайший.</p>
      <div className="lesson-plan__grades" role="radiogroup" aria-label="Класс">
        {catalog.map((g) => (
          <button key={g.grade} type="button" role="radio" aria-checked={grade === g.grade}
            className={grade === g.grade ? 'segmented__item segmented__item--active' : 'segmented__item'}
            onClick={() => { setGrade(g.grade); setUnitId('') }}>
            {g.grade} класс
          </button>
        ))}
      </div>
      {grade && (
        <div className="lesson-plan__units">
          {units.map((u) => (
            <label key={u.id} className={unitId === u.id ? 'lesson-plan__unit lesson-plan__unit--on' : 'lesson-plan__unit'}>
              <input type="radio" name="unit" value={u.id} checked={unitId === u.id} onChange={() => setUnitId(u.id)} />
              {u.title}
            </label>
          ))}
        </div>
      )}
      <button type="button" className="button button--primary" disabled={!unitId || busy || unitId === current?.id} onClick={save}>
        {busy ? 'Сохраняю…' : 'Сделать темой урока'}
      </button>
      {message && <p role="status">{message}</p>}
      {current && (
        <div className="lesson-plan__current">
          <h3>Сейчас: {current.grade} класс · {current.title}</h3>
          <Words words={current.words} />
        </div>
      )}
    </section>
  )
}

// Карточка на главной ученика: тема урока, слова и диалог по теме.
// Создаёт диалог по теме урока и открывает его.
export async function startLessonDialog(level) {
  const scenario = await api('/api/curriculum/dialog', { method: 'POST', body: { level } })
  tabStorage.setItem('speakup.scene', scenario.id)
  go('/dialog')
}

// Тема урока приходит с сервера один раз на экран.
export function useLessonUnit(studentId) {
  const [unit, setUnit] = useState(null)
  useEffect(() => {
    api('/api/curriculum/mine').then(setUnit).catch(() => {})
  }, [studentId])
  return unit
}

export function LessonCard({ unit }) {
  if (!unit) return null
  return (
    <section className="card lesson" aria-label="Слова урока">
      <div className="lesson__head">
        <div>
          <span className="journey__eyebrow">СЛОВА УРОКА · {unit.grade} КЛАСС</span>
          <h2>{unit.title}</h2>
          <p className="muted small">Нажми на слово, чтобы услышать, как оно звучит. Эти слова пригодятся в диалоге по теме урока.</p>
        </div>
      </div>
      <Words words={unit.words} />
    </section>
  )
}

// Ситуации темы урока для экрана диалогов.
export function useLessonScenarios() {
  const [ids, setIds] = useState([])
  useEffect(() => {
    api('/api/curriculum/mine').then((unit) => setIds(unit?.scenarios || [])).catch(() => {})
  }, [])
  return ids
}
