import { t } from '../strings.js'
import { go } from '../router.js'

const LEVELS = ['A1', 'A2', 'B1']
const MODES = [
  { key: 'construct', path: '/construct' },
  { key: 'dialog', path: '/dialog' },
]

export default function Home({ student, onLevel, onLogout }) {
  return (
    <div className="screen screen--home">
      <header className="topbar">
        <div className="brand brand--small">
          <div className="brand__name">{t('app.name')}</div>
        </div>
        <div className="topbar__actions">
          <button type="button" className="link-button" onClick={onLogout}>
            {t('common.logout')}
          </button>
        </div>
      </header>

      <main>
        <div className="home-intro"><span className="eyebrow">ТВОЯ ПРАКТИКА</span><h1 className="greeting">{t('home.greeting', { name: student.name })}</h1><p>Каждый разговор начинается с одной фразы. С чего начнём сегодня?</p></div>

        <div className="level">
          <span className="level__label">{t('home.level')}</span>
          <div className="segmented" role="radiogroup">
            {LEVELS.map((level) => (
              <button
                key={level}
                type="button"
                role="radio"
                aria-checked={student.level === level}
                className={student.level === level ? 'segmented__item segmented__item--active' : 'segmented__item'}
                onClick={() => onLevel(level)}
              >
                {level}
              </button>
            ))}
          </div>
        </div>

        <div className="modes-heading"><h2>Выбери свою практику</h2><span>01 — 02</span></div>
        <nav className="modes" aria-label="Режимы практики">
          {MODES.map((mode) => (
            <button key={mode.key} type="button" className={`mode mode--${mode.key}`} onClick={() => go(mode.path)}>
              <span className="mode__number">{mode.key === 'construct' ? '01 / THINK' : '02 / SPEAK'}</span>
              <span className="mode__art" aria-hidden="true">
                {mode.key === 'construct' ? (
                  <>
                    <span className="art-chip art-chip--1">I</span>
                    <span className="art-chip art-chip--2">went</span>
                    <span className="art-chip art-chip--3">to the shop</span>
                  </>
                ) : (
                  <>
                    <span className="art-bubble art-bubble--1">Hi! What would you like?</span>
                    <span className="art-bubble art-bubble--2">A coffee, please!</span>
                  </>
                )}
              </span>
              <span className="mode__title">{t(`modes.${mode.key}.title`)}</span>
              <span className="mode__text">{t(`modes.${mode.key}.text`)}</span>
              <span className="mode__link">Начать <span aria-hidden="true">↗</span></span>
            </button>
          ))}
        </nav>

        <footer className="home-footer">
          <a className="link-button" href="#/teacher">
            {t('home.teacherLink')}
          </a>
        </footer>
      </main>
    </div>
  )
}
