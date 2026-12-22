import { useEffect, useState } from 'react'
import { api, teacherHeaders } from '../api.js'
import { errorText, t } from '../strings.js'
import { plural } from '../format.js'

const day = (iso) => new Date(`${iso}T00:00:00`).toLocaleDateString('ru-RU', { day: '2-digit', month: '2-digit' })
export const shortDate = day

function reasonText(r) {
  if (r.kind === 'silent') return `не заходит ${r.days} ${plural(r.days, ['день', 'дня', 'дней'])}`
  if (r.kind === 'homework') return `не сдано заданий: ${r.count}`
  if (r.kind === 'drop') return `точность упала с ${r.before}% до ${r.after}%`
  return `за две недели ошибок на тему «${t(`errors.${r.category}`)}»: ${r.count}`
}

// Столбики по неделям: высота — верные фразы, подпись — точность.
export function Weeks({ weeks }) {
  const top = Math.max(1, ...weeks.map((w) => w.phrases))
  if (!weeks.some((w) => w.tries || w.dialogs)) return <p className="muted">Занятий за последние недели пока нет.</p>
  return (
    <ol className="weeks">
      {weeks.map((w) => (
        <li key={w.start} className={w.current ? 'weeks__item weeks__item--now' : 'weeks__item'}>
          <span className="weeks__value">{w.phrases}</span>
          <span className="weeks__bar" style={{ height: `${Math.max(3, (w.phrases / top) * 96)}px` }} />
          <b>{w.accuracy == null ? '—' : `${w.accuracy}%`}</b>
          <small>{w.current ? 'эта неделя' : `с ${day(w.start)}`}</small>
        </li>
      ))}
    </ol>
  )
}

function Growth({ weeks }) {
  const done = weeks.filter((w) => w.tries >= 5)
  if (done.length < 2) return null
  const [first, last] = [done[0], done[done.length - 1]]
  const diff = last.accuracy - first.accuracy
  return (
    <p className={diff >= 0 ? 'growth growth--up' : 'growth'}>
      С первого раза верно: было {first.accuracy}%, стало {last.accuracy}%
    </p>
  )
}

// Первая вкладка учителя: на кого обратить внимание, кого похвалить и как меняется класс.
export default function Overview({ teacher, onStudent, onAssign, onAccess }) {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [all, setAll] = useState(false)
  useEffect(() => {
    let active = true
    const load = () => api(`/api/teacher/class/${encodeURIComponent(teacher.class_code)}/insights`, { headers: teacherHeaders(teacher) })
      .then((value) => { if (active) { setData(value); setError('') } })
      .catch((err) => { if (active) setError(errorText(err.code)) })
    load()
    const timer = setInterval(load, 30000)
    return () => { active = false; clearInterval(timer) }
  }, [teacher.class_code, teacher.token])

  if (!data) return <p className="muted">{error || 'Загрузка…'}</p>
  if (!data.students) {
    return (
      <section className="card">
        <h2>В классе пока нет учеников</h2>
        {onAccess && <button type="button" className="button button--primary" onClick={onAccess}>Добавить учеников</button>}
      </section>
    )
  }
  const shown = all ? data.help : data.help.slice(0, 5)
  return (
    <div className="overview">
      <section className="card overview__help">
        <h2>На кого обратить внимание</h2>
        {data.help.length === 0 && <p className="muted">Сейчас всё спокойно: никто не пропал и не застрял на одной теме.</p>}
        <ul className="help-list">
          {shown.map((row) => {
            const topic = row.reasons.find((r) => r.kind === 'stuck')?.category
            return (
              <li key={row.id}>
                <button type="button" className="help-list__name" translate="no" onClick={() => onStudent(row.id)}>{row.name}</button>
                <span className="help-list__why">{row.reasons.map((r) => <span key={r.kind}>{reasonText(r)}</span>)}</span>
                {topic && <button type="button" className="button button--small" onClick={() => onAssign({ category: topic, ids: [row.id] })}>Дать задание</button>}
              </li>
            )
          })}
        </ul>
        {data.help.length > 5 && <button type="button" className="link-button" onClick={() => setAll(!all)}>{all ? 'Свернуть' : `Показать всех (${data.help.length})`}</button>}
      </section>

      <section className="card">
        <h2>Верные фразы по неделям</h2>
        <Weeks weeks={data.weeks} />
        <Growth weeks={data.weeks} />
        <p className="muted small">Высота столбика — сколько фраз собрано верно, процент — сколько из всех попыток удалось с первого раза.</p>
      </section>

      <section className="card">
        <h2>Кого похвалить</h2>
        {data.praise.length === 0 ? <p className="muted">Здесь появятся ученики, у которых точность заметно выросла за неделю.</p> : (
          <ul className="help-list">
            {data.praise.map((row) => (
              <li key={row.id}>
                <button type="button" className="help-list__name" translate="no" onClick={() => onStudent(row.id)}>{row.name}</button>
                <span className="help-list__why"><span>точность выросла с {row.before}% до {row.after}%</span></span>
              </li>
            ))}
          </ul>
        )}
      </section>

      {data.not_started.length > 0 && (
        <section className="card overview__help">
          <h2>Ещё ни разу не заходили: {data.not_started.length}</h2>
          <p translate="no">{data.not_started.map((s) => s.name).join(', ')}</p>
          {onAccess && <button type="button" className="button button--small" onClick={onAccess}>Коды для входа</button>}
        </section>
      )}
    </div>
  )
}
