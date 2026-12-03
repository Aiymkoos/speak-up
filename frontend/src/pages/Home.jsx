import { t } from '../strings.js'
import { go } from '../router.js'
import SpeakPal from '../components/SpeakPal.jsx'
import { loadProgress, pointsFor } from '../progress.js'
import { plural } from '../format.js'

const LEVELS = [
  { id: 'A1', label: 'A1 · Старт', desc: 'Простые фразы о себе, школе и покупках' },
  { id: 'A2', label: 'A2 · База', desc: 'Уверенные диалоги в кафе, поездках и городе' },
  { id: 'B1', label: 'B1 · Свободно', desc: 'Сложные времена, мнения и живое общение' },
]

export default function Home({ student, onLevel, onLogout }) {
  const currentLevel = LEVELS.find((l) => l.id === student.level) || LEVELS[1]
  const progress = loadProgress(student)
  const points = pointsFor(progress)
  const nextMilestone = (Math.floor(points / 50) + 1) * 50

  const quickTry = () => {
    sessionStorage.setItem('speakup.quickstart', 'Мен кеше дүкенге бардым')
    go('/construct')
  }

  return (
    <div className="screen screen--home">
      <header className="topbar">
        <div className="brand brand--small">
          <span className="wordmark-badge wordmark-badge--sm">SU</span>
          <span className="brand__name">{t('app.name')}</span>
          <span className="class-pill">{student.class_name}</span>
        </div>
        <div className="topbar__actions">
          <a className="link-button" href="#/teacher">
            {t('home.teacherLink')}
          </a>
          <button type="button" className="link-button link-button--muted" onClick={onLogout}>
            {t('common.logout')}
          </button>
        </div>
      </header>

      <main>
        <section className="hero-card">
          <div className="hero-card__main">
            <SpeakPal className="hero-pal" />
            <span className="hero-card__kicker">ТВОЙ ПЛАН НА СЕГОДНЯ</span>
            <h1 className="greeting">{t('home.greeting', { name: student.name })}</h1>
            <p className="hero-card__sub">
              Сначала потренируйся собирать фразы из блоков без ошибок, а затем закрепи их в разговоре с персонажем.
            </p>
            <div className="hero-card__actions">
              <button type="button" className="button button--mango" onClick={quickTry}>
                ⚡ Попробовать на готовом примере
              </button>
            </div>
          </div>

          <div className="level-panel">
            <div className="level-panel__head">
              <span className="level__label">{t('home.level')}</span>
              <span className="level-panel__badge">{student.level}</span>
            </div>
            <div className="segmented" role="radiogroup">
              {LEVELS.map((lvl) => (
                <button
                  key={lvl.id}
                  type="button"
                  role="radio"
                  aria-checked={student.level === lvl.id}
                  className={student.level === lvl.id ? 'segmented__item segmented__item--active' : 'segmented__item'}
                  onClick={() => onLevel(lvl.id)}
                >
                  {lvl.id}
                </button>
              ))}
            </div>
            <p className="level-panel__desc">{currentLevel.desc}</p>
          </div>
        </section>

        <section className="journey" aria-label="Твои достижения на этом устройстве">
          <div className="journey__intro"><span className="journey__icon" aria-hidden="true">✦</span><div><span className="journey__eyebrow">ТВОЯ КОЛЛЕКЦИЯ</span><h2>Каждое занятие — шаг вперёд</h2><p>Награды сохраняются в этом браузере.</p></div></div>
          <div className="journey__stats"><div><strong>{points}</strong><span>{plural(points, ['очко', 'очка', 'очков'])}</span></div><div><strong>{progress.phrases.length}</strong><span>{plural(progress.phrases.length, ['фраза', 'фразы', 'фраз'])}</span></div><div><strong>{progress.dialogs.length}</strong><span>{plural(progress.dialogs.length, ['диалог', 'диалога', 'диалогов'])}</span></div></div>
          <div className="journey__progress"><span>До следующей отметки: {nextMilestone - points} очков</span><div className="journey__track" role="progressbar" aria-label="Путь до следующей отметки" aria-valuemin={0} aria-valuemax={50} aria-valuenow={points % 50}><span style={{ width: `${(points % 50) * 2}%` }} /></div></div>
        </section>

        <div className="section-bar">
          <h2 className="section-bar__title">Выбери режим тренировки</h2>
          <span className="section-bar__hint">Рекомендуем идти по порядку: Шаг 1 → Шаг 2</span>
        </div>

        <nav className="modes" aria-label="Режимы практики">
          <button type="button" className="mode mode--construct" onClick={() => go('/construct')}>
            <div className="mode__top">
              <span className="mode__pill">ШАГ 1 · КОНСТРУКТОР</span>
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

            <span className="mode__cta">Начать сборку фраз →</span>
          </button>

          <button type="button" className="mode mode--dialog" onClick={() => go('/dialog')}>
            <div className="mode__top">
              <span className="mode__pill">ШАГ 2 · РОЛЕВОЙ ЧАТ</span>
              <span className="mode__time">6 ситуаций</span>
            </div>
            <h3 className="mode__title">{t('modes.dialog.title')}</h3>
            <p className="mode__text">{t('modes.dialog.text')}</p>

            <div className="mode__preview mode__preview--chat" aria-hidden="true">
              <span className="mini-bubble mini-bubble--ai">Hi! What would you like to eat?</span>
              <span className="mini-bubble mini-bubble--me">I&apos;d like a cheeseburger, please!</span>
            </div>

            <span className="mode__cta">Открыть диалоги →</span>
          </button>
        </nav>
      </main>
    </div>
  )
}
