import { useEffect, useState } from 'react'
import { Study } from '../components/Practice.jsx'
import { api } from '../api.js'
import { errorText, t } from '../strings.js'
import { go } from '../router.js'
import { plural } from '../format.js'
import { League, ProgressPanel } from '../components/Progress.jsx'
import { LessonCard, startLessonDialog, useLessonUnit } from '../components/Lesson.jsx'

const LEVELS = [
  { id: 'A1', label: 'Легко', desc: 'Короткие фразы о себе, школе и покупках' },
  { id: 'A2', label: 'Средне', desc: 'Диалоги в кафе, в поездке и в городе' },
  { id: 'B1', label: 'Сложно', desc: 'Прошедшее время, своё мнение, живой разговор' },
]

// Первый экран: что сделать сегодня и одна главная кнопка.
function TodayPlan({ student, unit, sets, onSessionLost }) {
  const [progress, setProgress] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    api('/api/progress/me')
      .then((value) => { if (active) setProgress(value) })
      .catch((err) => { if (active && err.status === 401) onSessionLost() })
    return () => { active = false }
  }, [student.student_id])

  const today = progress?.today
  const goalPhrases = today?.goal.phrases ?? 5
  const goalDialogs = today?.goal.dialogs ?? 1
  const phrases = Math.min(today?.phrases ?? 0, goalPhrases)
  const dialogs = Math.min(today?.dialogs ?? 0, goalDialogs)
  const homework = sets.filter((s) => s.correct == null)

  const openDialog = async () => {
    if (!unit) return go('/dialog')
    setBusy(true)
    setError('')
    try {
      await startLessonDialog(student.level)
    } catch (err) {
      setError(errorText(err.code))
      setBusy(false)
    }
  }
  const openHomework = () => {
    const box = document.querySelector('.work details')
    if (box) { box.open = true; box.scrollIntoView({ behavior: 'smooth', block: 'center' }) }
  }

  const items = [
    {
      id: 'phrases', done: phrases >= goalPhrases, action: () => go('/construct'),
      title: `Собери ${goalPhrases} ${plural(goalPhrases, ['фразу', 'фразы', 'фраз'])} в конструкторе`,
      note: `${phrases} из ${goalPhrases}`, cta: 'Собрать фразы',
    },
    {
      id: 'dialog', done: dialogs >= goalDialogs, action: openDialog,
      title: unit ? `Поговори по теме урока «${unit.title}»` : 'Проведи один разговор с персонажем',
      note: `${dialogs} из ${goalDialogs}`, cta: unit ? 'Начать диалог по теме урока' : 'Выбрать разговор',
    },
    ...(homework.length ? [{
      id: 'homework', done: false, action: openHomework,
      title: homework.length === 1 ? 'Сделай задание от учителя' : `Сделай задания от учителя (${homework.length})`,
      note: 'ждёт тебя', cta: 'Открыть задание',
    }] : []),
  ]
  const next = items.find((item) => !item.done)

  return (
    <section className="hero-card today">
      <div className="hero-card__main">
        <span className="hero-card__kicker">ТВОЙ ПЛАН НА СЕГОДНЯ</span>
        <h1 className="greeting">Привет, {student.name}!</h1>
        <ol className="today__list">
          {items.map((item, i) => (
            <li key={item.id} className={item.done ? 'today__item today__item--done' : item === next ? 'today__item today__item--next' : 'today__item'}>
              <span className="today__mark" aria-hidden="true">{item.done ? '✓' : i + 1}</span>
              <button type="button" className="today__link" onClick={item.action} disabled={busy}>{item.title}</button>
              <span className="today__note">{item.done ? 'готово' : item.note}</span>
            </li>
          ))}
        </ol>
        {next ? (
          <button type="button" className="button button--mango today__go" onClick={next.action} disabled={busy}>
            {busy ? 'Готовлю…' : `${next.cta} →`}
          </button>
        ) : (
          <>
            <p className="hero-card__sub">План на сегодня выполнен, +{today?.bonus ?? 30} очков! Хочешь ещё? Попробуй быстрый ответ.</p>
            <button type="button" className="button button--mango today__go" onClick={() => go('/rapid')}>Быстрый ответ →</button>
          </>
        )}
        {error && <p role="alert" className="form-error">{error}</p>}
      </div>
    </section>
  )
}

export default function Home({ student, onLevel, onLogout, onSessionLost }) {
  const currentLevel = LEVELS.find((l) => l.id === student.level) || LEVELS[1]
  const unit = useLessonUnit(student.student_id)
  const [data, setData] = useState(null)
  useEffect(() => {
    let active = true
    async function sync() {
      try {
        const response = await api('/api/practice/mine')
        if (active) setData(response)
      } catch (err) {
        if (active && err.status === 401) onSessionLost()
      }
    }
    sync()
    const timer = setInterval(sync, 30000)
    return () => { active = false; clearInterval(timer) }
  }, [student.student_id])

  return (
    <div className="screen screen--home">
      <header className="topbar">
        <div className="brand brand--small">
          <span className="wordmark-badge wordmark-badge--sm">SU</span>
          <span className="brand__name">{t('app.name')}</span>
          <span className="class-pill">{student.class_name}</span><span className="voice-name">{student.name}</span>
        </div>
        <div className="topbar__actions">
          <button type="button" className="link-button link-button--muted" onClick={onLogout}>
            {t('common.logout')}
          </button>
        </div>
      </header>

      <main>
        <TodayPlan student={student} unit={unit} sets={data?.sets || []} onSessionLost={onSessionLost} />

        <Study sets={data?.sets || []} onFinish={(result) => setData((prev) => ({ ...prev, sets: prev.sets.map((s) => (s.id === result.id ? result : s)) }))} />
        <LessonCard unit={unit} />

        <div className="section-bar">
          <h2 className="section-bar__title">Все режимы</h2>
        </div>

        <nav className="modes" aria-label="Режимы практики">
          <button type="button" className="mode mode--construct" onClick={() => go('/construct')}>
            <div className="mode__top">
              <span className="mode__pill">КОНСТРУКТОР</span>
              <span className="mode__time">2–3 мин</span>
            </div>
            <h3 className="mode__title">{t('modes.construct.title')}</h3>
            <p className="mode__text">{t('modes.construct.text')}</p>
            <div className="mode__preview" aria-hidden="true">
              <span className="mini-chip mini-chip--blue">I</span>
              <span className="mini-chip mini-chip--coral">went</span>
              <span className="mini-chip mini-chip--teal">to the shop</span>
              <span className="mini-chip mini-chip--mango">yesterday</span>
            </div>
            <span className="mode__cta">Собрать фразу →</span>
          </button>

          <button type="button" className="mode mode--dialog" onClick={() => go('/dialog')}>
            <div className="mode__top">
              <span className="mode__pill">РАЗГОВОР</span>
              <span className="mode__time">5 мин</span>
            </div>
            <h3 className="mode__title">{t('modes.dialog.title')}</h3>
            <p className="mode__text">{t('modes.dialog.text')}</p>
            <div className="mode__preview mode__preview--chat" aria-hidden="true">
              <span className="mini-bubble mini-bubble--ai">Hi! What would you like to eat?</span>
              <span className="mini-bubble mini-bubble--me">I&apos;d like a cheeseburger, please!</span>
            </div>
            <span className="mode__cta">Выбрать разговор →</span>
          </button>

          <button type="button" className="mode mode--rapid" onClick={() => go('/rapid')}>
            <div className="mode__top">
              <span className="mode__pill">НА СКОРОСТЬ</span>
              <span className="mode__time">8 реплик · 2 мин</span>
            </div>
            <h3 className="mode__title">Быстрый ответ</h3>
            <p className="mode__text">Собеседник говорит реплику, а у тебя несколько секунд, чтобы начать отвечать. Учит отвечать без перевода в голове</p>
            <div className="mode__preview mode__preview--rapid" aria-hidden="true">
              <span className="mini-bubble mini-bubble--ai">Where are you from?</span>
              <span className="rapid-chip">⏱ 6 с</span>
            </div>
            <span className="mode__cta">Начать быстрый ответ →</span>
          </button>

          <button type="button" className="mode mode--pair" onClick={() => go('/pair')}>
            <div className="mode__top">
              <span className="mode__pill">С ОДНОКЛАССНИКОМ</span>
              <span className="mode__time">8 реплик · 5 мин</span>
            </div>
            <h3 className="mode__title">Диалог в паре</h3>
            <p className="mode__text">Один создаёт пару и получает код, второй вводит этот код. Говорите по ролям по очереди, модератор подскажет и разберёт ошибки</p>
            <div className="mode__preview mode__preview--chat" aria-hidden="true">
              <span className="mini-bubble mini-bubble--ai">Can I help you?</span>
              <span className="mini-bubble mini-bubble--me">I&apos;m looking for a T-shirt.</span>
            </div>
            <span className="mode__cta">Начать в паре →</span>
          </button>

          <button type="button" className="mode mode--sounds" onClick={() => go('/sounds')}>
            <div className="mode__top">
              <span className="mode__pill">ПРОИЗНОШЕНИЕ</span>
              <span className="mode__time">3 мин</span>
            </div>
            <h3 className="mode__title">Звуки и ударение</h3>
            <p className="mode__text">Th, w и v, долгий и короткий i, ударение в длинных словах. Скажи фразу и посмотри разбор по словам</p>
            <div className="mode__preview" aria-hidden="true">
              <span className="mini-chip mini-chip--blue">com</span>
              <span className="mini-chip mini-chip--coral">PU</span>
              <span className="mini-chip mini-chip--teal">ter</span>
            </div>
            <span className="mode__cta">Тренировать звуки →</span>
          </button>
        </nav>

        <ProgressPanel onLogout={onSessionLost} />
        <League />

        <div className="level-panel">
          <div className="level-panel__head">
            <span className="level__label">Сложность заданий</span>
            <span className="level-panel__badge">{currentLevel.label} · {currentLevel.id}</span>
          </div>
          <div className="segmented" role="radiogroup" aria-label="Сложность заданий">
            {LEVELS.map((lvl) => (
              <button
                key={lvl.id}
                type="button"
                role="radio"
                aria-checked={student.level === lvl.id}
                className={student.level === lvl.id ? 'segmented__item segmented__item--active' : 'segmented__item'}
                onClick={() => onLevel(lvl.id)}
              >
                {lvl.label}
              </button>
            ))}
          </div>
          <p className="level-panel__desc">{currentLevel.desc}. Если слишком легко или трудно, поменяй здесь.</p>
        </div>
      </main>
    </div>
  )
}
