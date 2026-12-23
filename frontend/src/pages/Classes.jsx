import { useEffect, useState } from 'react'
import Screen from '../components/Screen.jsx'
import { CityArt } from '../components/Art.jsx'
import LangSwitch from '../components/LangSwitch.jsx'
import { api, teacherHeaders } from '../api.js'
import { errorText } from '../strings.js'
import { plural } from '../format.js'
import { tabStorage } from '../session.js'

export const LEVEL_NAMES = { A1: 'Легко · A1', A2: 'Средне · A2', B1: 'Сложно · B1' }
// Одинаковые имена сервер не добавляет. Учитель должен узнать об этом сразу, а не на уроке.
export const SKIPPED_KEY = 'speakup.skipped'
export const parseNames = (text) => text.split(/[\n;,]+/).map((line) => line.replace(/^\s*\d+[.)]?\s*/, '').trim()).filter(Boolean)

export function NamesField({ value, onChange, label = 'Список учеников' }) {
  const count = parseNames(value).length
  return (
    <label className="field">
      <span className="field__label">{label}</span>
      <textarea className="input textarea" rows={6} value={value} onChange={(e) => onChange(e.target.value)} translate="no" placeholder={'Айым Т.\nДанияр К.\nСофия М.'} />
      <span className="field__help">Каждый ученик с новой строки, можно вставить столбец из Excel. Хватит имени и первой буквы фамилии.</span>
      {count > 0 && <span className="field__help">В списке {count} {plural(count, ['ученик', 'ученика', 'учеников'])}</span>}
    </label>
  )
}

function NewClass({ teacher, onDone, onCancel }) {
  const [name, setName] = useState('')
  const [level, setLevel] = useState('A2')
  const [names, setNames] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const submit = async (event) => {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      const room = await api('/api/account/classes', { method: 'POST', headers: teacherHeaders(teacher), body: { name, level, students: parseNames(names) } })
      if (room.skipped.length) tabStorage.setItem(SKIPPED_KEY, JSON.stringify(room.skipped))
      onDone(room)
    } catch (err) {
      setError(errorText(err.code))
      setBusy(false)
    }
  }
  return (
    <form className="card new-class" onSubmit={submit}>
      <h2>Новый класс</h2>
      <label className="field">
        <span className="field__label">Название</span>
        <input className="input" value={name} onChange={(e) => setName(e.target.value)} placeholder="Например, 7 «Б»" maxLength={60} required autoFocus />
      </label>
      <label className="field">
        <span className="field__label">Сложность для начала</span>
        <select className="input" value={level} onChange={(e) => setLevel(e.target.value)}>
          {Object.entries(LEVEL_NAMES).map(([id, label]) => <option key={id} value={id}>{label}</option>)}
        </select>
      </label>
      <NamesField value={names} onChange={setNames} />
      {error && <p className="form-error" role="alert">{error}</p>}
      <div className="form-actions">
        <button type="submit" className="button button--primary" disabled={busy || !name.trim()}>{busy ? 'Создаю…' : 'Создать класс'}</button>
        {onCancel && <button type="button" className="button" onClick={onCancel}>Отменить</button>}
      </div>
    </form>
  )
}

function PasswordForm({ teacher, onToken, onClose }) {
  const [old, setOld] = useState('')
  const [fresh, setFresh] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const submit = async (event) => {
    event.preventDefault()
    if (fresh.length < 8) return setError(errorText('password_short'))
    setBusy(true)
    try {
      const data = await api('/api/account/password', { method: 'POST', headers: teacherHeaders(teacher), body: { old, new: fresh } })
      onToken(data.token)
      onClose()
    } catch (err) {
      setError(errorText(err.code))
      setBusy(false)
    }
  }
  return (
    <form className="card" onSubmit={submit}>
      <h2>Сменить пароль</h2>
      <label className="field"><span className="field__label">Нынешний пароль</span>
        <input className="input" type="password" autoComplete="current-password" value={old} onChange={(e) => setOld(e.target.value)} required /></label>
      <label className="field"><span className="field__label">Новый пароль</span>
        <input className="input" type="password" autoComplete="new-password" minLength={8} value={fresh} onChange={(e) => setFresh(e.target.value)} required />
        <span className="field__help">От 8 символов. На других устройствах нужно будет войти заново.</span></label>
      {error && <p className="form-error" role="alert">{error}</p>}
      <div className="form-actions">
        <button type="submit" className="button button--primary" disabled={busy}>Сохранить</button>
        <button type="button" className="button" onClick={onClose}>Отменить</button>
      </div>
    </form>
  )
}

export default function Classes({ teacher, onOpen, onToken, onLogout }) {
  const [classes, setClasses] = useState(null)
  const [form, setForm] = useState('')
  const [error, setError] = useState('')

  const load = () => api('/api/account/me', { headers: teacherHeaders(teacher) })
    .then((data) => { setClasses(data.classes); setError('') })
    .catch((err) => { if (err.status === 401) onLogout(); else setError(errorText(err.code)) })
  useEffect(() => { load() }, [teacher.token])

  return (
    <Screen title="Мои классы" back={null} wide actions={(
      <>
        <LangSwitch />
        <button type="button" className="link-button" onClick={() => setForm('password')}>Сменить пароль</button>
        <button type="button" className="link-button" onClick={onLogout}>Выйти</button>
      </>
    )}>
      <div className="classes-city"><CityArt fit="xMidYMax slice" /></div>
      {error && <div className="notice notice--error"><span>{error}</span><button type="button" className="button" onClick={load}>Повторить</button></div>}
      {!classes && !error && <p className="muted">Загрузка…</p>}
      {form === 'password' && <PasswordForm teacher={teacher} onToken={onToken} onClose={() => setForm('')} />}
      {classes && classes.length > 0 && (
        <div className="class-grid">
          {classes.map((c) => (
            <button key={c.class_code} type="button" className="card class-tile" onClick={() => onOpen(c)}>
              <b translate="no">{c.class_name}</b>
              <span>{c.students} {plural(c.students, ['ученик', 'ученика', 'учеников'])}</span>
              <span className="class-tile__go">Открыть →</span>
            </button>
          ))}
          {form !== 'class' && <button type="button" className="class-tile class-tile--new" onClick={() => setForm('class')}>+ Новый класс</button>}
        </div>
      )}
      {classes?.length === 0 && (
        <div className="notice notice--info">
          <p>Создайте класс и вставьте список учеников. Приложение даст каждому личный код, а вы распечатаете карточки и раздадите их.</p>
        </div>
      )}
      {classes && (form === 'class' || classes.length === 0) && (
        <NewClass teacher={teacher} onDone={(room) => onOpen(room, 'access')} onCancel={classes.length ? () => setForm('') : null} />
      )}
    </Screen>
  )
}
