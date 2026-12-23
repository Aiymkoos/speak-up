import { useEffect, useRef, useState } from 'react'
import { Study } from '../components/Practice.jsx'
import { api } from '../api.js'
import { errorText, t } from '../strings.js'
import { go } from '../router.js'
import LangSwitch from '../components/LangSwitch.jsx'
import { plural } from '../format.js'
import { CityArt, ModeArt } from '../components/Art.jsx'
import { tabStorage } from '../session.js'
import { League, ProgressPanel } from '../components/Progress.jsx'
import { LessonCard, startLessonDialog, useLessonUnit } from '../components/Lesson.jsx'

const LEVELS = [
  { id: 'A1', label: 'Легко', desc: 'Короткие фразы о себе, школе и покупках' },
  { id: 'A2', label: 'Средне', desc: 'Диалоги в кафе, в поездке и в городе' },
  { id: 'B1', label: 'Сложно', desc: 'Прошедшее время, своё мнение, живой разговор' },
]

const MODES = [
  { path: '/construct', title: 'Мысль → фраза', time: '2–3 минуты', text: 'Напиши мысль по-казахски или по-русски и собери её по-английски из блоков' },
  { path: '/dialog', title: 'Разговор', time: '5 минут', text: 'Поговори с персонажем в кафе, в поездке, в школе. Подсказки рядом' },
  { path: '/rapid', title: 'Быстрый ответ', time: '2 минуты', text: 'Собеседник говорит реплику, а у тебя несколько секунд, чтобы начать отвечать' },
  { path: '/pair', title: 'Диалог в паре', time: '5 минут', text: 'Создай пару, дай код однокласснику и говорите по ролям' },
  { path: '/sounds', title: 'Звуки и ударение', time: '3 минуты', text: 'Скажи фразу и посмотри разбор по словам: th, w и v, ударение' },
]

// Места на карте: нажатие сразу начинает разговор. Координаты в процентах от рисунка.
const PLACES = [
  { id: 'intro', title: 'Знакомство', x: 8.6, y: 53 },
  { id: 'school', title: 'В школе', x: 26.6, y: 30 },
  { id: 'cafe', title: 'Кафе', x: 46.8, y: 44 },
  { id: 'directions', title: 'Спросить дорогу', x: 62, y: 56 },
  { id: 'shop', title: 'Магазин', x: 73.5, y: 40 },
  { id: 'airport', title: 'Аэропорт', x: 89, y: 57 },
]

function City({ lesson }) {
  const box = useRef(null)
  const here = PLACES.find((p) => lesson.includes(p.id)) || PLACES[2]
  // На телефоне город шире экрана: сразу показываем место, куда зовём.
  useEffect(() => {
    const el = box.current
    if (el) el.scrollLeft = (el.scrollWidth * here.x) / 100 - el.clientWidth / 2
  }, [here.id])
  const visit = (id) => {
    tabStorage.setItem('speakup.scene', id)
    go('/dialog')
  }
  return (
    <div className="city" ref={box}>
      <div className="city__map">
        <CityArt />
        <nav aria-label="Куда пойдём разговаривать">
          {PLACES.map((p) => (
            <button key={p.id} type="button" className={p.id === here.id ? 'pin pin--here' : 'pin'} style={{ left: `${p.x}%`, top: `${p.y}%` }} onClick={() => visit(p.id)}>
              {p.title}
            </button>
          ))}
        </nav>
      </div>
    </div>
  )
}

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
  const homework = sets.filter((s) => s.correct == null && !s.personal)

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
    const box = document.querySelector('.work [data-from="teacher"]')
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
      <div className="today__hello">
        <h1 className="greeting">Привет, <span translate="no">{student.name}</span>!</h1>
        <p>Нажми на место в городе, чтобы поговорить, или иди по плану на сегодня.</p>
      </div>
      <div className="hero-card__main">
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
          <span className="class-pill" translate="no">{student.class_name}</span>
        </div>
        <div className="topbar__actions">
          <LangSwitch />
          <button type="button" className="link-button link-button--muted" onClick={onLogout}>
            {t('common.logout')}
          </button>
        </div>
      </header>

      <main>
        <City lesson={unit?.scenarios || []} />
        <TodayPlan student={student} unit={unit} sets={data?.sets || []} onSessionLost={onSessionLost} />

        <Study sets={data?.sets || []} onFinish={(result) => setData((prev) => ({ ...prev, sets: prev.sets.map((s) => (s.id === result.id ? result : s)) }))} />

        <div className="section-bar">
          <h2 className="section-bar__title">Все режимы</h2>
        </div>

        <nav className="modes" aria-label="Режимы практики">
          {MODES.map((mode) => (
            <button key={mode.path} type="button" className="mode" onClick={() => go(mode.path)}>
              <ModeArt path={mode.path} />
              <span className="mode__body">
                <span className="mode__title">{mode.title}</span>
                <span className="mode__text">{mode.text}</span>
                <span className="mode__time">{mode.time}</span>
              </span>
            </button>
          ))}
        </nav>

        <LessonCard unit={unit} />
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
