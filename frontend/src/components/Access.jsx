import { useEffect, useState } from 'react'
import { api, teacherHeaders } from '../api.js'
import { errorText } from '../strings.js'
import { tabStorage } from '../session.js'
import { relativeDay } from '../format.js'
import { tr } from '../i18n/index.js'
import { LEVEL_NAMES, NamesField, parseNames, SKIPPED_KEY } from '../pages/Classes.jsx'
import Qr, { joinLink } from './Qr.jsx'

// Вход для учеников: код класса, личные коды, карточки для печати и правка списка.
export default function Access({ teacher, onChange, onClassGone, onRenamed }) {
  const [students, setStudents] = useState(null)
  const [names, setNames] = useState('')
  const [adding, setAdding] = useState(false)
  const [editing, setEditing] = useState(null)
  const [message, setMessage] = useState('')
  const [skipped, setSkipped] = useState(() => { try { return JSON.parse(tabStorage.getItem(SKIPPED_KEY)) || [] } catch { return [] } })
  useEffect(() => tabStorage.removeItem(SKIPPED_KEY), [])
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [screen, setScreen] = useState(false)
  const [room, setRoom] = useState({ name: teacher.class_name, level: teacher.level || 'A2' })
  const headers = teacherHeaders(teacher)
  const base = `/api/account/classes/${teacher.class_code}`
  const site = window.location.host

  const run = async (work) => {
    setBusy(true)
    setError('')
    setMessage('')
    setSkipped([])
    try {
      await work()
      onChange()
      return true
    } catch (err) {
      setError(errorText(err.code))
      return false
    } finally {
      setBusy(false)
    }
  }
  const load = () => api(`${base}/students`, { headers }).then(setStudents).catch((err) => setError(errorText(err.code)))
  useEffect(() => {
    load()
    api('/api/account/me', { headers }).then((me) => {
      const mine = me.classes.find((c) => c.class_code === teacher.class_code)
      if (mine) setRoom({ name: mine.class_name, level: mine.level })
    }).catch(() => {})
  }, [teacher.class_code])
  useEffect(() => {
    if (!screen) return undefined
    const onKey = (e) => { if (e.key === 'Escape') setScreen(false) }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [screen])

  const add = (event) => {
    event.preventDefault()
    run(async () => {
      const data = await api(`${base}/students`, { method: 'POST', headers, body: { names: parseNames(names) } })
      setStudents(data.students)
      setNames('')
      setAdding(false)
      setMessage(`Добавлено: ${data.added}.`)
      setSkipped(data.skipped)
    })
  }
  const rename = (event) => {
    event.preventDefault()
    run(async () => {
      await api(`/api/account/students/${editing.id}`, { method: 'PATCH', headers, body: { name: editing.name } })
      setEditing(null)
      await load()
    })
  }
  const recode = (s) => {
    if (!window.confirm(tr(`${s.name}: выдать новый код? Старая карточка перестанет работать.`))) return
    run(async () => {
      const data = await api(`/api/account/students/${s.id}/code`, { method: 'POST', headers })
      setStudents((list) => list.map((x) => (x.id === s.id ? { ...x, code: data.code } : x)))
      setMessage(`${s.name}, новый код: ${data.code}`)
    })
  }
  const remove = (s) => {
    if (!window.confirm(tr(`${s.name}: удалить из класса? Фразы, диалоги и результаты исчезнут навсегда.`))) return
    run(async () => {
      await api(`/api/account/students/${s.id}`, { method: 'DELETE', headers })
      setStudents((list) => list.filter((x) => x.id !== s.id))
    })
  }
  const saveClass = (event) => {
    event.preventDefault()
    run(async () => {
      const data = await api(base, { method: 'PATCH', headers, body: room })
      onRenamed(data)
      setMessage('Сохранено.')
    })
  }
  const removeClass = async () => {
    setMessage('')
    const answer = window.prompt(tr(`Класс, все ученики и их результаты исчезнут навсегда. Чтобы удалить, введите название класса: ${teacher.class_name}`))
    if (answer === null) return
    if (answer.trim() !== teacher.class_name) return setError('Название не совпало, класс не удалён.')
    setBusy(true)
    try {
      await api(base, { method: 'DELETE', headers })
      onClassGone()
    } catch (err) {
      setError(errorText(err.code))
      setBusy(false)
    }
  }
  const print = () => {
    document.body.classList.add('printing-cards')
    window.addEventListener('afterprint', () => document.body.classList.remove('printing-cards'), { once: true })
    window.print()
  }

  return (
    <>
      <section className="card access no-print">
        <Qr text={joinLink(teacher.class_code)} />
        <div className="access__main">
          <h2>Как ученикам войти</h2>
          <ol>
            <li>Открыть сайт <b translate="no">{site}</b> или навести камеру на QR-код</li>
            <li>Ввести код класса <b className="code" translate="no">{teacher.class_code}</b></li>
            <li>Ввести свой личный код с карточки</li>
          </ol>
          <div className="form-actions">
            <button type="button" className="button button--primary" disabled={!students?.length} onClick={print}>Напечатать карточки</button>
            <button type="button" className="button" onClick={() => setScreen(true)}>Показать на экране</button>
          </div>
        </div>
      </section>

      {message && <p className="notice notice--info" role="status">{message}</p>}
      {skipped.length > 0 && (
        <div className="notice notice--error notice--stack" role="alert">
          <p><b>Не добавлены, такое имя уже есть:</b> <span translate="no">{skipped.join(', ')}</span></p>
          <p>Если это тёзки, добавьте их ещё раз с другой буквой или полной фамилией.</p>
        </div>
      )}
      {error && <p className="notice notice--error" role="alert">{error}</p>}

      <section className="card no-print">
        <div className="card__head">
          <h2>Личные коды</h2>
          {!adding && <button type="button" className="button button--small" onClick={() => setAdding(true)}>+ Добавить учеников</button>}
        </div>
        {adding && (
          <form onSubmit={add}>
            <NamesField value={names} onChange={setNames} label="Кого добавить" />
            <div className="form-actions">
              <button type="submit" className="button button--primary" disabled={busy || !parseNames(names).length}>Добавить</button>
              <button type="button" className="button" onClick={() => setAdding(false)}>Отменить</button>
            </div>
          </form>
        )}
        {!students && !error && <p className="muted">Загрузка…</p>}
        {students?.length === 0 && !adding && <p className="muted">В классе пока никого нет. Добавьте учеников списком.</p>}
        <ul className="roster">
          {students?.map((s) => (
            <li key={s.id} className="roster__row">
              {editing?.id === s.id ? (
                <form className="roster__edit" onSubmit={rename}>
                  <input className="input" value={editing.name} onChange={(e) => setEditing({ ...editing, name: e.target.value })} aria-label="Имя ученика" maxLength={60} autoFocus required />
                  <button type="submit" className="button button--small button--primary" disabled={busy}>Сохранить</button>
                  <button type="button" className="button button--small" onClick={() => setEditing(null)}>Отменить</button>
                </form>
              ) : (
                <>
                  <span className="roster__name"><b translate="no">{s.name}</b><small className="muted">{s.last_active ? <>Последний вход: {relativeDay(s.last_active)}</> : 'Входа ещё не было'}</small></span>
                  <span className="code" translate="no">{s.code}</span>
                  <span className="roster__tools">
                    <button type="button" className="link-button" onClick={() => setEditing({ id: s.id, name: s.name })}>Переименовать</button>
                    <button type="button" className="link-button" disabled={busy} onClick={() => recode(s)}>Новый код</button>
                    <button type="button" className="link-button link-button--danger" disabled={busy} onClick={() => remove(s)}>Удалить</button>
                  </span>
                </>
              )}
            </li>
          ))}
        </ul>
      </section>

      <details className="card class-settings no-print">
        <summary>Настройки класса</summary>
        <form onSubmit={saveClass}>
          <label className="field"><span className="field__label">Название</span>
            <input className="input" value={room.name} onChange={(e) => setRoom({ ...room, name: e.target.value })} maxLength={60} required /></label>
          <label className="field"><span className="field__label">Сложность для начала</span>
            <select className="input" value={room.level} onChange={(e) => setRoom({ ...room, level: e.target.value })}>
              {Object.entries(LEVEL_NAMES).map(([id, label]) => <option key={id} value={id}>{label}</option>)}
            </select></label>
          <div className="form-actions">
            <button type="submit" className="button button--primary" disabled={busy}>Сохранить</button>
            <button type="button" className="link-button link-button--danger" disabled={busy} onClick={removeClass}>Удалить класс</button>
          </div>
        </form>
      </details>

      <div className="cards-print">
        {students?.map((s) => (
          <div key={s.id} className="login-card">
            <Qr text={joinLink(teacher.class_code, s.code)} />
            <div>
              <b className="login-card__name" translate="no">{s.name}</b>
              <span translate="no">Speak Up · {teacher.class_name}</span>
              <span translate="no">{site}</span>
              <span>Код класса: <b className="code" translate="no">{teacher.class_code}</b></span>
              <span>Личный код: <b className="code" translate="no">{s.code}</b></span>
            </div>
          </div>
        ))}
      </div>

      {screen && (
        <div className="board" role="dialog" aria-label="Вход в класс" onClick={() => setScreen(false)}>
          <h2 translate="no">{teacher.class_name}</h2>
          <Qr text={joinLink(teacher.class_code)} />
          <p translate="no">{site}</p>
          <p>Код класса</p>
          <strong className="code" translate="no">{teacher.class_code}</strong>
          <button type="button" className="button">Закрыть</button>
        </div>
      )}
    </>
  )
}
