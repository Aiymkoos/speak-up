import { useEffect, useRef, useState } from 'react'
import { Assign } from '../components/Practice.jsx'
import Report from '../components/Report.jsx'
import { League } from '../components/Progress.jsx'
import { PlanPicker } from '../components/Lesson.jsx'
import Screen from '../components/Screen.jsx'
import Access from '../components/Access.jsx'
import { Icon } from '../components/icons.jsx'
import LangSwitch from '../components/LangSwitch.jsx'
import Overview, { Weeks } from '../components/Overview.jsx'
import { api, teacherHeaders } from '../api.js'
import { tabStorage } from '../session.js'
import { errorText, t } from '../strings.js'
import { percent, plural, relativeDay } from '../format.js'

const REFRESH_MS = 8000

// Плавно «досчитать» число до нового значения.
function CountUp({ value }) {
  const [shown, setShown] = useState(0)
  const from = useRef(0)
  useEffect(() => {
    const start = performance.now()
    const begin = from.current
    let frame
    const tick = (now) => {
      const p = Math.min(Math.max(now - start, 0) / 700, 1)
      setShown(Math.round(begin + (value - begin) * (1 - (1 - p) ** 3)))
      if (p < 1) frame = requestAnimationFrame(tick)
      else from.current = value
    }
    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [value])
  return shown
}

function StudentCard({ teacher, studentId, onClose, onAssign }) {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  useEffect(() => {
    api(`/api/teacher/student/${studentId}`, { headers: teacherHeaders(teacher) })
      .then(setData)
      .catch((err) => setError(errorText(err.code)))
  }, [studentId])
  useEffect(() => {
    const onKey = (e) => { if (e.key === 'Escape') onClose() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  return (
    <div className="drawer-backdrop" onClick={onClose}>
      <aside className="drawer" onClick={(e) => e.stopPropagation()} role="dialog" aria-label={t('teacher.studentCard')}>
        <div className="drawer__head">
          <div>
            <div className="muted small">{t('teacher.studentCard')}</div>
            <h2 className="drawer__title">{data?.name || '…'}</h2>
          </div>
          <button type="button" className="button button--small" onClick={onClose}>{t('teacher.close')}</button>
        </div>
        {error && <div className="notice notice--error">{error}</div>}
        {data && (
          <>
            <div className="mini-stats">
              <span><b>{data.phrases}</b> {plural(data.phrases, ['фраза', 'фразы', 'фраз'])}</span>
              <span><b>{data.dialogs}</b> {plural(data.dialogs, ['диалог', 'диалога', 'диалогов'])}</span>
              <span><b>{data.errors}</b> {plural(data.errors, ['ошибка', 'ошибки', 'ошибок'])}</span>
            </div>
            <h3 className="section-title">По неделям</h3>
            <Weeks weeks={data.weeks} />
            <h3 className="section-title">{t('teacher.frequent')}</h3>
            {data.categories.length === 0 && <p className="muted">{t('teacher.noErrors')}</p>}
            {data.categories.map((c) => (
              <section key={c.category} className="card-error">
                <div className="card-error__head">
                  <span className={`tag tag--${c.category}`}>{t(`errors.${c.category}`)}</span>
                  <b>× {c.count}</b>
                  <button type="button" className="button button--small" onClick={() => onAssign(c.category)}>Дать задание</button>
                </div>
                {c.examples.map((e, i) => (
                  <div key={i} className="card-error__example">
                    <span className={c.category === 'context' ? undefined : 'strike'}>{e.student_text}</span>
                    <span className="arrow">{c.category === 'context' ? '· например:' : '→'}</span>
                    <span className="right">{e.corrected}</span>
                    <span className="muted small"> · {t(`teacher.source${{ dialog: 'Dialog', rapid: 'Rapid', pair: 'Pair' }[e.source] || 'Phrase'}`)}, {relativeDay(e.created_at)}</span>
                  </div>
                ))}
              </section>
            ))}
          </>
        )}
      </aside>
    </div>
  )
}

function ExerciseSheet({ sheet, className, onClose }) {
  const [answers, setAnswers] = useState(false)
  const topic = t(`errors.${sheet.category}`)
  return (
    <section className="card sheet" id="print-sheet">
      <div className="sheet__head no-print">
        <div>
          <h2 className="section-title">{t('teacher.exercisesFor', { topic })}</h2>
          <p className="muted small">{sheet.source === 'llm' ? t('teacher.sourceLlm') : t('teacher.sourceBank')} · {sheet.level}</p>
        </div>
        <div className="sheet__actions">
          <button type="button" className="button button--small" onClick={() => setAnswers((v) => !v)}>
            {answers ? t('teacher.hideAnswers') : t('teacher.showAnswers')}
          </button>
          <button type="button" className="button button--small button--primary" onClick={() => window.print()}>
            {t('teacher.print')}
          </button>
          <button type="button" className="button button--small" onClick={onClose}>{t('teacher.close')}</button>
        </div>
      </div>
      <div className="print-only">
        <h2>{t('teacher.exercisesFor', { topic })} · {className} · {sheet.level}</h2>
        <p>{t('teacher.nameLine')}</p>
      </div>
      <ol className="sheet__list">
        {sheet.exercises.map((e, i) => (
          <li key={i} className="sheet__item" style={{ animationDelay: `${i * 60}ms` }}>
            <span className="sheet__kind">{i + 1}. {t(`teacher.kind.${e.kind}`)}</span>
            <span className="sheet__prompt">{e.prompt}</span>
            <span className="sheet__line" />
            {answers && <span className="sheet__answer">{t('teacher.answer')}: {e.answer}</span>}
          </li>
        ))}
      </ol>
    </section>
  )
}

const TABS = [
  { id: 'main', icon: 'target', label: 'Главное' },
  { id: 'class', icon: 'users', label: 'Ученики' },
  { id: 'homework', icon: 'pencil', label: 'Задания' },
  { id: 'lesson', icon: 'book', label: 'Тема урока' },
  { id: 'report', icon: 'chart', label: 'Отчёт' },
  { id: 'league', icon: 'cup', label: 'Лига' },
  { id: 'access', icon: 'key', label: 'Коды и список', own: true },
]
export const TAB_KEY = 'speakup.teacherTab'

export default function Teacher({ teacher, onLogout, onClasses, onRenamed }) {
  const own = Boolean(teacher.account)
  const tabs = TABS.filter((item) => own || !item.own)
  const [tab, setTab] = useState(() => {
    const saved = tabStorage.getItem(TAB_KEY)
    return tabs.some((item) => item.id === saved) ? saved : 'main'
  })
  const [plan, setPlan] = useState(null)
  const openTab = (id) => { setTab(id); tabStorage.setItem(TAB_KEY, id) }
  const [stats, setStats] = useState(null)
  const [error, setError] = useState('')
  const [selected, setSelected] = useState(null)
  const [card, setCard] = useState(null)
  const [sheet, setSheet] = useState(null)
  const [generating, setGenerating] = useState(false)
  const sheetRef = useRef(null)

  // Пока прошлый запрос не вернулся, новый не шлём: на медленной сети они копились бы.
  const loading = useRef(false)
  const load = () => {
    if (loading.current) return
    loading.current = true
    api(`/api/teacher/class/${encodeURIComponent(teacher.class_code)}/stats`, { headers: teacherHeaders(teacher) })
      .then((data) => {
        setStats(data)
        setError('')
      })
      .catch((err) => {
        if (err.code === 'wrong_pin') onLogout()
        else setError(errorText(err.code))
      })
      .finally(() => { loading.current = false })
  }

  useEffect(() => {
    load()
    const id = setInterval(load, REFRESH_MS)
    return () => clearInterval(id)
  }, [teacher.class_code, teacher.token])

  const errorRows = (stats?.categories || []).filter((c) => c.students_affected > 0)
  const topic = selected || errorRows[0]?.category

  const generate = async () => {
    setSheet(null)
    setSelected(topic)
    setGenerating(true)
    try {
      const data = await api('/api/teacher/exercises', {
        method: 'POST',
        headers: { ...teacherHeaders(teacher), 'X-Class-Code': teacher.class_code },
        body: { category: topic, level: stats.level, count: 10 },
      })
      setSheet(data)
      setTimeout(() => sheetRef.current?.scrollIntoView({ behavior: 'smooth' }), 50)
    } catch (err) {
      setError(errorText(err.code))
    } finally {
      setGenerating(false)
    }
  }

  const actions = (
    <>
      <LangSwitch />
      {onClasses && <button type="button" className="link-button" onClick={onClasses}>Мои классы</button>}
      <button type="button" className="link-button" onClick={onLogout}>{t('common.logout')}</button>
    </>
  )
  const assign = (value) => { setPlan(value); openTab('homework') }

  return (
    <Screen title={own ? teacher.class_name : `Демо-класс ${teacher.class_name}`} back={null} actions={actions} wide>
      {error && (
        <div className="notice notice--error">
          <span>{error}</span>
          <button type="button" className="button" onClick={load}>{t('common.retry')}</button>
        </div>
      )}
      {!stats && !error && <p className="muted">{t('common.loading')}</p>}

      {stats && (
        <>
          {!own && (
            <p className="notice notice--info no-print">
              <span>Это демо: 12 учеников выдуманы, остальных добавили гости сайта, а список менять нельзя. Чтобы завести свой класс, выйдите и зарегистрируйтесь.</span>
            </p>
          )}
          <nav className="teacher-tabs no-print" role="tablist" aria-label="Разделы панели">
            {tabs.map((item) => (
              <button key={item.id} type="button" role="tab" aria-selected={tab === item.id}
                className={tab === item.id ? 'teacher-tabs__item teacher-tabs__item--active' : 'teacher-tabs__item'}
                onClick={() => openTab(item.id)}>
                <Icon name={item.icon} /> {item.label}
              </button>
            ))}
          </nav>

          {tab === 'main' && <Overview teacher={teacher} onStudent={setCard} onAssign={assign} onAccess={own ? () => openTab('access') : null} />}
          {tab === 'access' && <Access teacher={teacher} onChange={load} onRenamed={onRenamed} onClassGone={onClasses} />}
          {tab === 'class' && (
            <>
              <p className="muted small no-print tiles-note">Числа за всё время. За неделю или месяц смотрите во вкладке «Отчёт».</p>
              <div className="tiles no-print">
                {['students', 'phrases', 'dialogs', 'errors'].map((key, i) => (
                  <div key={key} className={`tile tile--${i}`}>
                    <div className="tile__value"><CountUp value={stats.totals[key]} /></div>
                    <div className="tile__label">{t(`teacher.${key}`)}</div>
                  </div>
                ))}
              </div>

              <section className="card no-print">
                <h2 className="section-title">{t('teacher.classList')} <span className="muted small">· за всё время</span></h2>
                <p className="muted small">Нажмите на ученика, чтобы открыть его карточку с ошибками. Диалоги — завершённые: с персонажем и в паре с одноклассником.</p>
                <div className="table-wrap">
                  <table className="table table--class">
                    <thead>
                      <tr>
                        <th>{t('teacher.colName')}</th>
                        <th className="num">{t('teacher.colPhrases')}</th>
                        <th className="num">{t('teacher.colDialogs')}</th>
                        <th className="num">{t('teacher.colErrors')}</th>
                        <th>{t('teacher.colLastActive')}</th>
                      </tr>
                    </thead>
                    <tbody>
                      {stats.students.map((s) => (
                        <tr key={s.id} className="row-link" onClick={() => setCard(s.id)} tabIndex={0} onKeyDown={(e) => e.key === 'Enter' && setCard(s.id)} title={t('teacher.openCard')}>
                          <td><span className="name-dot" translate="no">{s.name.charAt(0)}</span><span translate="no">{s.name}</span><span className="row-link__go">Открыть →</span></td>
                          <td className="num">{s.phrases}</td>
                          <td className="num">{s.dialogs}</td>
                          <td className="num">{s.errors}</td>
                          <td>{relativeDay(s.last_active)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>

              <section className="card no-print">
                <h2 className="section-title">{t('teacher.topErrors')}</h2>
                {errorRows.length === 0 ? <p className="muted">Ошибок пока нет.</p> : (
                  <>
                    <p className="muted small">{t('teacher.thresholdNote', { n: stats.threshold })}. {t('teacher.chartHint')}. Онлайн-задание для всего класса — во вкладке «Задания».</p>
                    <ul className="bars">
                      {errorRows.map((c, i) => (
                        <li key={c.category}>
                          <button
                            type="button"
                            className={c.category === topic ? 'bar bar--selected' : 'bar'}
                            disabled={generating} onClick={() => { setSheet(null); setSelected(c.category) }}
                          >
                            <span className="bar__label">{t(`errors.${c.category}`)}</span>
                            <span className="bar__track">
                              <span className={`bar__fill tag--${c.category}`} style={{ width: percent(c.share_students), animationDelay: `${i * 70}ms` }} />
                            </span>
                            <span className="bar__value">
                              {percent(c.share_students)}
                              <span className="muted small"> · {t('teacher.studentsAffected', { n: c.students_affected, total: stats.totals.students })}</span>
                            </span>
                          </button>
                        </li>
                      ))}
                    </ul>
                  </>
                )}
                {topic && errorRows.some((c) => c.category === topic) && (
                  <button type="button" className="button button--primary generate" onClick={generate} disabled={generating}>
                    {generating ? t('teacher.generating') : `${t('teacher.generate')}: ${t(`errors.${topic}`)}`}
                  </button>
                )}
              </section>
              <div ref={sheetRef}>
                {sheet?.category === topic && sheet && <ExerciseSheet sheet={sheet} className={stats.class_name} onClose={() => setSheet(null)} />}
              </div>
            </>
          )}
          {tab === 'lesson' && <PlanPicker teacher={teacher} />}
          {tab === 'homework' && <Assign key={JSON.stringify(plan)} teacher={teacher} stats={stats} plan={plan} onStudent={setCard} />}
          {tab === 'report' && <Report teacher={teacher} />}
          {tab === 'league' && <League teacher={teacher} />}
        </>
      )}

      {card && <StudentCard teacher={teacher} studentId={card} onClose={() => setCard(null)} onAssign={(category) => { setCard(null); assign({ category, ids: [card] }) }} />}
    </Screen>
  )
}
