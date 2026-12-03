import { useRef, useState } from 'react'
import { api } from '../api.js'
import { errorText, t } from '../strings.js'
import SpeakPal from '../components/SpeakPal.jsx'

const EXAMPLES = {
  kk: {
    label: 'Қазақша',
    thought: 'Мен кеше дүкенге бардым',
    note: 'В казахском глагол «бардым» стоит в самом конце, а в английском went встаёт сразу после I.',
  },
  ru: {
    label: 'Русский',
    thought: 'Я вчера ходил в магазин',
    note: 'В английском строгий порядок: кто → действие → куда → когда. Слово yesterday уходит в конец.',
  },
}

export default function Login({ initialTab = 'student', onStudent, onTeacher }) {
  const [tab, setTab] = useState(initialTab)
  const [demoLang, setDemoLang] = useState('kk')
  const [name, setName] = useState('')
  const [classCode, setClassCode] = useState('')
  const [pin, setPin] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const nameRef = useRef(null)

  const switchTab = (next) => {
    setTab(next)
    setError('')
  }

  const loginStudent = async (studentName, code) => {
    setBusy(true)
    setError('')
    try {
      onStudent(await api('/api/auth/student', { method: 'POST', body: { name: studentName, class_code: code } }))
    } catch (err) {
      setError(errorText(err.code))
    } finally {
      setBusy(false)
    }
  }

  const loginTeacher = async (code, teacherPin) => {
    setBusy(true)
    setError('')
    try {
      const session = await api('/api/auth/teacher', { method: 'POST', body: { class_code: code, pin: teacherPin } })
      onTeacher({ ...session, pin: teacherPin.trim() })
    } catch (err) {
      setError(errorText(err.code))
    } finally {
      setBusy(false)
    }
  }

  const submit = async (event) => {
    event.preventDefault()
    if (tab === 'student') {
      await loginStudent(name, classCode)
    } else {
      await loginTeacher(classCode, pin)
    }
  }

  const activeDemo = EXAMPLES[demoLang]

  const startDemo = () => {
    if (tab === 'teacher') {
      loginTeacher('9A-2026', '1234')
      return
    }
    if (!name.trim()) {
      setError('Сначала напиши своё имя для входа в демо-класс.')
      nameRef.current?.focus()
      return
    }
    loginStudent(name.trim(), '9A-2026')
  }

  return (
    <div className={tab === 'teacher' ? 'login-shell login-shell--teacher' : 'login-shell'}>
      <section className="login-intro">
        <div className="login-intro__top">
          <div className="login-wordmark">
            <span className="wordmark-badge">SU</span>
            <span>Speak Up</span>
          </div>
          <span className="lang-badge">KZ / RU → EN</span>
        </div>

        <div className="login-intro__content">
          <SpeakPal className="welcome-pal" />
          <h1>От слов в голове — к живому разговору на английском</h1>
          <p className="login-intro__lead">
            Интерактивный тренажёр для школьников: учит строить английские фразы без дословного перевода и тренирует речь в реальных ситуациях.
          </p>

          <div className="demo-preview">
            <div className="demo-preview__bar">
              <span className="demo-preview__tag">Как это работает</span>
              <div className="demo-lang-switch" role="group" aria-label="Язык примера">
                {Object.entries(EXAMPLES).map(([key, item]) => (
                  <button
                    key={key}
                    type="button"
                    aria-pressed={demoLang === key}
                    className={demoLang === key ? 'demo-lang-btn demo-lang-btn--on' : 'demo-lang-btn'}
                    onClick={() => setDemoLang(key)}
                  >
                    {item.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="demo-preview__thought">«{activeDemo.thought}»</div>

            <div className="demo-preview__arrow" aria-hidden="true">↓ перестраиваем по правилам английского</div>

            <div className="demo-preview__chunks">
              <span className="demo-chip demo-chip--who">I <small>кто</small></span>
              <span className="demo-chip demo-chip--action">went <small>действие</small></span>
              <span className="demo-chip demo-chip--where">to the shop <small>куда</small></span>
              <span className="demo-chip demo-chip--when">yesterday <small>когда</small></span>
            </div>

            <p className="demo-preview__note">{activeDemo.note}</p>
          </div>
        </div>

        <div className="login-intro__steps">
          <span className="step-pill step-pill--1">1. Собери из блоков</span>
          <span className="step-pill step-pill--2">2. Произнеси вслух</span>
          <span className="step-pill step-pill--3">3. Поговори в диалоге</span>
        </div>
      </section>

      <form className="card login" onSubmit={submit}>
        <div className="login-heading">
          <h2>{tab === 'teacher' ? 'Вход для учителя' : 'Начать практику'}</h2>
          <p>{tab === 'teacher' ? 'Введи код класса и PIN, чтобы открыть панель, или используй демо-вход.' : 'Введи имя и код класса от учителя или зайди в готовый демо-класс.'}</p>
        </div>

        <div className="tabs" role="tablist">
          {['student', 'teacher'].map((key) => (
            <button
              key={key}
              type="button"
              role="tab"
              aria-selected={tab === key}
              className={tab === key ? 'tabs__item tabs__item--active' : 'tabs__item'}
              onClick={() => switchTab(key)}
            >
              {t(`login.${key}Tab`)}
            </button>
          ))}
        </div>

        {tab === 'student' && (
          <label className="field">
            <span className="field__label">{t('login.name')}</span>
            <input
              className="input"
              ref={nameRef}
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder={t('login.namePlaceholder')}
              autoComplete="given-name"
              maxLength={60}
              required
            />
          </label>
        )}

        <label className="field">
          <span className="field__label">{t('login.classCode')}</span>
          <input
            className="input"
            value={classCode}
            onChange={(e) => setClassCode(e.target.value)}
            placeholder={t('login.classCodePlaceholder')}
            autoCapitalize="characters"
            maxLength={32}
            required
          />
          <span className="field__help">Код демо-класса: <b>9A-2026</b></span>
        </label>

        {tab === 'teacher' && (
          <label className="field">
            <span className="field__label">{t('login.pin')}</span>
            <input
              className="input"
              value={pin}
              onChange={(e) => setPin(e.target.value)}
              placeholder="1234"
              inputMode="numeric"
              type="password"
              maxLength={16}
              required
            />
          </label>
        )}

        {error && <p className="form-error" role="alert">{error}</p>}

        <button type="submit" className="button button--primary button--block" disabled={busy}>
          {busy ? t('common.loading') : t(tab === 'student' ? 'login.studentSubmit' : 'login.teacherSubmit')}
        </button>

        <div className="quick-demo">
          <span className="quick-demo__label">{tab === 'student' ? 'Для демо достаточно написать своё имя' : 'Вход в демонстрационный класс'}</span>
          <button
            type="button"
            className="button button--mango button--block"
            disabled={busy}
            onClick={startDemo}
          >
            {tab === 'student' ? 'Войти как ученик (демо 9A-2026) →' : 'Открыть панель учителя (демо) →'}
          </button>
        </div>
      </form>
    </div>
  )
}
