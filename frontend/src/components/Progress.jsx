import { useEffect, useState } from 'react'
import { api, teacherHeaders } from '../api.js'
import { plural } from '../format.js'
import { PupilFace } from './Art.jsx'
import { Icon } from './icons.jsx'

const BADGE_ICONS = { first_dialog: 'chat', phrases50: 'puzzle', streak3: 'flame', streak7: 'medal', goals5: 'target', rapid10: 'bolt', pair: 'users' }

const dialogsWord = (n) => plural(n, ['диалог', 'диалога', 'диалогов'])
const pointsWord = (n) => plural(n, ['очко', 'очка', 'очков'])

// Уровень персонажа, серия, цель дня и награды ученика.
export function ProgressPanel({ onLogout }) {
  const [data, setData] = useState(null)
  const [error, setError] = useState(false)
  const [badge, setBadge] = useState(null)
  useEffect(() => {
    let active = true
    const load = () =>
      api('/api/progress/me')
        .then((value) => { if (active) { setData(value); setError(false) } })
        .catch((err) => { if (active) { if (err.status === 401) onLogout?.(); else setError(true) } })
    load()
    const id = setInterval(load, 30000)
    return () => { active = false; clearInterval(id) }
  }, [])

  if (!data) {
    return <section className="journey progress-panel"><p className="muted">{error ? 'Не удалось загрузить прогресс' : 'Загружаем прогресс…'}</p></section>
  }
  const { level } = data
  const span = level.next ? level.next - level.start : 1
  const share = level.next ? Math.min(1, (data.xp - level.start) / span) : 1

  return (
    <section className="journey progress-panel" aria-label="Твой прогресс">
      <div className="progress-panel__hero">
        <span className="progress-panel__avatar" aria-hidden="true"><PupilFace /><b>{level.n}</b></span>
        <div className="progress-panel__level">
          <span className="journey__eyebrow">ТВОЁ ЗВАНИЕ · {data.xp} {pointsWord(data.xp).toUpperCase()}</span>
          <h2>{level.title}</h2>
          <div className="journey__track" role="progressbar" aria-label="Путь до следующего звания" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(share * 100)}>
            <span style={{ width: `${share * 100}%` }} />
          </div>
          <p>{level.next ? `До звания «${level.next_title}»: ${level.next - data.xp} ${pointsWord(level.next - data.xp)}` : 'Высшее звание!'}</p>
        </div>
        <div className={data.streak_today ? 'streak streak--on' : 'streak'}>
          <span className="streak__flame" aria-hidden="true"><Icon name="flame" size={30} /></span>
          <strong>{data.streak}</strong>
          <span>{plural(data.streak, ['день', 'дня', 'дней'])} подряд</span>
          <small>{data.streak_today ? 'Сегодня засчитан' : data.streak ? 'Позанимайся сегодня, чтобы не прервать' : 'Начни серию сегодня'}</small>
        </div>
      </div>

      <div className="progress-panel__row">
        <div className="week" aria-label="Занятия на этой неделе">
          {data.week.map((d) => (
            <span key={d.day} className={['week__day', d.active && 'week__day--active', d.goal && 'week__day--goal', d.today && 'week__day--today'].filter(Boolean).join(' ')} title={d.goal ? 'Цель дня выполнена' : d.active ? 'Был активен' : ''}>
              <i aria-hidden="true">{d.goal ? '★' : d.active ? '●' : ''}</i>{d.label}
            </span>
          ))}
        </div>
      </div>

      <div className="badges" aria-label="Награды">
        {data.badges.map((b) => (
          <button type="button" key={b.id} aria-pressed={badge?.id === b.id} className={b.earned ? 'badge-item badge-item--earned' : 'badge-item'}
            onClick={() => setBadge(badge?.id === b.id ? null : b)}>
            <span className="badge-item__coin" aria-hidden="true"><Icon name={BADGE_ICONS[b.id]} size={26} /></span>{b.title}
          </button>
        ))}
      </div>
      <p className="badges__hint muted small" aria-live="polite">
        {badge ? `${badge.earned ? '✓ Получено. ' : 'Как получить: '}${badge.hint}` : 'Нажми на награду, чтобы узнать, как её получить.'}
      </p>
    </section>
  )
}

// Лига недели между классами и командный челлендж.
export function League({ teacher }) {
  const [data, setData] = useState(null)
  const [error, setError] = useState(false)
  useEffect(() => {
    let active = true
    const load = () =>
      api(teacher ? '/api/teacher/league' : '/api/league', teacher ? { headers: { ...teacherHeaders(teacher), 'X-Class-Code': teacher.class_code } } : {})
        .then((value) => { if (active) { setData(value); setError(false) } })
        .catch(() => { if (active) setError(true) })
    load()
    const id = setInterval(load, 30000)
    return () => { active = false; clearInterval(id) }
  }, [teacher?.class_code])

  if (!data) return error ? null : <section className="card league no-print"><p className="muted">Загружаем лигу…</p></section>
  const left = `${data.days_left} ${plural(data.days_left, ['ДЕНЬ', 'ДНЯ', 'ДНЕЙ'])}`
  const c = data.challenge
  const share = c.target ? Math.min(1, c.done / c.target) : 0
  return (
    <section className="card league no-print" aria-label="Лига классов">
      <div className="league__head">
        <div>
          <span className="journey__eyebrow">{data.total_classes < 2 ? `ИТОГИ НЕДЕЛИ · ОСТАЛОСЬ ${left}` : `ЛИГА НЕДЕЛИ · ОСТАЛОСЬ ${left}`}</span>
          <h2>{data.total_classes < 2 ? 'Неделя класса' : data.place ? `${data.place} место из ${data.total_classes}` : 'Лига классов'}</h2>
          {data.total_classes > 1 && <p className="muted small">Неделя идёт с понедельника. Место считается по очкам на одного ученика, поэтому маленький класс может обогнать большой.</p>}
        </div>
        <span className="league__cup" aria-hidden="true"><Icon name={data.total_classes < 2 ? 'target' : 'cup'} size={34} /></span>
      </div>

      <ol className="league__table">
        {data.table.map((row) => (
          <li key={row.class_name + row.place} className={row.mine ? 'league__row league__row--mine' : 'league__row'}>
            {data.total_classes > 1 && <span className="league__place">{row.place}</span>}
            <span className="league__name">{!row.mine ? row.class_name : teacher ? `${row.class_name} · ваш класс` : `${row.class_name} · твой класс`}</span>
            <span className="league__meta">{row.active}/{row.students} активны · {row.phrases} {plural(row.phrases, ['фраза', 'фразы', 'фраз'])} · {row.dialogs} {dialogsWord(row.dialogs)}</span>
            <b className="league__score" title="очков на одного ученика">{Math.round(row.xp_per_student)}<small>{pointsWord(Math.round(row.xp_per_student))} на ученика</small></b>
          </li>
        ))}
      </ol>

      <div className="challenge">
        <div className="challenge__head">
          <b>{c.title}</b>
          <span>{c.done}/{c.target}</span>
        </div>
        <p>Весь класс проводит {c.target} {dialogsWord(c.target)} за неделю, по {c.per_student} на каждого. Считаются ролевые диалоги и разговоры в парах.</p>
        <div className="journey__track" role="progressbar" aria-label="Прогресс челленджа" aria-valuemin={0} aria-valuemax={c.target} aria-valuenow={c.done}>
          <span style={{ width: `${share * 100}%` }} />
        </div>
        {share >= 1 && <p className="challenge__done">Челлендж выполнен! 🎉</p>}
      </div>

      {data.top.length > 0 && (
        <div className="league__top">
          <b>Лучшие в классе на этой неделе</b>
          <ol>
            {data.top.map((s, i) => <li key={i}><span translate="no">{s.name}</span> · {s.xp} {pointsWord(s.xp)}</li>)}
          </ol>
        </div>
      )}
    </section>
  )
}
