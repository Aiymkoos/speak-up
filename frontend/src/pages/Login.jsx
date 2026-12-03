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
    <div className="screen screen--center">
      <div className="brand">
        <div className="logo" aria-hidden="true">
          <span className="logo__bubble">Hi!</span>
          <span className="logo__bubble logo__bubble--back">Сәлем!</span>
        </div>
        <div className="brand__name">{t('app.name')}</div>
        <div className="brand__tagline">{t('app.tagline')}</div>
      </div>

      <form className="card login" onSubmit={submit}>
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
      </form>
    </div>
  )
}
