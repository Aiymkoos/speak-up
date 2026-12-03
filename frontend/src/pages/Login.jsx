import { useState } from 'react'
import { api } from '../api.js'
import { errorText, t } from '../strings.js'

export default function Login({ initialTab = 'student', onStudent, onTeacher }) {
  const [tab, setTab] = useState(initialTab)
  const [name, setName] = useState('')
  const [classCode, setClassCode] = useState('')
  const [pin, setPin] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const switchTab = (next) => {
    setTab(next)
    setError('')
  }

  const submit = async (event) => {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      if (tab === 'student') {
        onStudent(await api('/api/auth/student', { method: 'POST', body: { name, class_code: classCode } }))
      } else {
        const session = await api('/api/auth/teacher', { method: 'POST', body: { class_code: classCode, pin } })
        onTeacher({ ...session, pin: pin.trim() })
      }
    } catch (err) {
      setError(errorText(err.code))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="login-shell">
      <section className="login-intro">
        <div className="login-wordmark"><span className="wordmark-icon">S<span>↗</span></span> Speak Up</div>
        <div className="login-intro__content">
          <span className="eyebrow">ПРАКТИКА АНГЛИЙСКОГО</span>
          <h1>Твои мысли.<br /><em>Твой английский.</em></h1>
          <p>Собирай фразы, пробуй говорить и находи уверенность в каждом разговоре.</p>
          <div className="intro-phrase" aria-hidden="true"><span>think</span><span>→</span><strong>speak</strong><span>✳</span></div>
        </div>
        <div className="login-intro__foot">МАЛЕНЬКИЕ ШАГИ. БОЛЬШИЕ РАЗГОВОРЫ.</div>
      </section>

      <form className="card login" onSubmit={submit}>
        <div className="login-heading"><span className="eyebrow">РАДЫ ТЕБЯ ВИДЕТЬ</span><h2>Начнём?</h2><p>Выбери, как хочешь войти.</p></div>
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
          <span className="field__help">Код можно узнать у учителя.</span>
        </label>

        {tab === 'teacher' && (
          <label className="field">
            <span className="field__label">{t('login.pin')}</span>
            <input
              className="input"
              value={pin}
              onChange={(e) => setPin(e.target.value)}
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
        <p className="login-note">Практикуйся в своём темпе ✦</p>
      </form>
    </div>
  )
}
