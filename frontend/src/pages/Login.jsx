import { useEffect, useRef, useState } from 'react'
import { api } from '../api.js'
import { errorText } from '../strings.js'
import LangSwitch from '../components/LangSwitch.jsx'
import { CityArt } from '../components/Art.jsx'
import { Icon } from '../components/icons.jsx'

const DEMO = '9A-2026'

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

function Example() {
  const [lang, setLang] = useState('kk')
  const example = EXAMPLES[lang]
  return (
    <div className="demo-preview">
      <div className="demo-preview__bar">
        <span className="demo-preview__tag">Как это работает</span>
        <div className="demo-lang-switch" role="group" aria-label="Язык примера">
          {Object.entries(EXAMPLES).map(([key, item]) => (
            <button key={key} type="button" aria-pressed={lang === key} translate="no"
              className={lang === key ? 'demo-lang-btn demo-lang-btn--on' : 'demo-lang-btn'} onClick={() => setLang(key)}>
              {item.label}
            </button>
          ))}
        </div>
      </div>
      <div className="demo-preview__thought" translate="no">«{example.thought}»</div>
      <div className="demo-preview__arrow" aria-hidden="true">↓ перестраиваем по правилам английского</div>
      <div className="demo-preview__chunks">
        <span className="demo-chip demo-chip--who">I <small>кто</small></span>
        <span className="demo-chip demo-chip--action">went <small>действие</small></span>
        <span className="demo-chip demo-chip--where">to the shop <small>куда</small></span>
        <span className="demo-chip demo-chip--when">yesterday <small>когда</small></span>
      </div>
      <p className="demo-preview__note">{example.note}</p>
    </div>
  )
}

function Field({ label, help, ...input }) {
  return (
    <label className="field">
      <span className="field__label">{label}</span>
      <input className="input" {...input} />
      {help && <span className="field__help">{help}</span>}
    </label>
  )
}

// Общая логика отправки: занято, ошибка, успех.
function useSend() {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const send = async (path, body, onDone) => {
    setBusy(true)
    setError('')
    try {
      onDone(await api(path, { method: 'POST', body }))
    } catch (err) {
      setError(errorText(err.code))
    } finally {
      setBusy(false)
    }
  }
  return { busy, error, setError, send }
}

function StudentForm({ invite, onStudent }) {
  const [classCode, setClassCode] = useState(invite?.classCode || '')
  const [code, setCode] = useState(invite?.code || '')
  const [name, setName] = useState('')
  const [password, setPassword] = useState('')
  const [room, setRoom] = useState(null)
  const { busy, error, setError, send } = useSend()

  // Узнаём класс по коду: показываем название и нужные поля.
  useEffect(() => {
    setRoom(null)
    if (classCode.trim().length < 6) return undefined
    let active = true
    const timer = setTimeout(() => {
      api(`/api/auth/class/${encodeURIComponent(classCode.trim())}`).then((data) => { if (active) setRoom(data) }).catch(() => {})
    }, 350)
    return () => { active = false; clearTimeout(timer) }
  }, [classCode])

  const enter = (classText, personal) => send('/api/auth/code', { class_code: classText, code: personal }, onStudent)
  // QR с личной карточки: в нём уже есть оба кода.
  const started = useRef(false)
  useEffect(() => {
    if (!invite?.code || started.current) return
    started.current = true
    enter(invite.classCode, invite.code)
  }, [])

  const kind = room?.kind || 'codes'
  const submit = (event) => {
    event.preventDefault()
    if (kind === 'codes') enter(classCode, code)
    else send('/api/auth/student', { name, class_code: classCode, password }, onStudent)
  }

  return (
    <form onSubmit={submit}>
      <Field label="Код класса" value={classCode} autoCapitalize="characters" autoComplete="off" maxLength={32} required
        placeholder="Например, K7M2QX" onChange={(e) => { setClassCode(e.target.value); setError('') }} />
      {room && <p className="login__class">✓ <b translate="no">{room.class_name}</b></p>}
      {kind === 'codes' ? (
        <Field label="Твой личный код" value={code} autoCapitalize="characters" autoComplete="off" maxLength={16} required
          placeholder="6 знаков с карточки" help="Код на карточке, которую дал учитель. Потерял? Учитель выдаст новый."
          onChange={(e) => { setCode(e.target.value); setError('') }} />
      ) : (
        <Field label="Твоё имя" value={name} autoComplete="given-name" maxLength={60} required
          placeholder="Например, Айдар" onChange={(e) => { setName(e.target.value); setError('') }} />
      )}
      {kind === 'password' && (
        <Field label="Пароль ученика" type="password" value={password} autoComplete="current-password" maxLength={128} required
          help="Если входишь впервые, придумай пароль от 8 символов и запомни его."
          onChange={(e) => { setPassword(e.target.value); setError('') }} />
      )}
      {error && <p className="form-error" role="alert">{error}</p>}
      <button type="submit" className="button button--primary button--block" disabled={busy}>{busy ? 'Загрузка…' : 'Войти'}</button>
    </form>
  )
}

function StudentDemo({ onStudent }) {
  const [name, setName] = useState('')
  const { busy, error, send } = useSend()
  return (
    <form className="quick-demo" onSubmit={(e) => { e.preventDefault(); send('/api/auth/student', { name, class_code: DEMO }, onStudent) }}>
      <b className="quick-demo__title">Нет кода? Попробуй без регистрации</b>
      <span className="quick-demo__label">Это общий демо-класс: подойдёт любое имя, но данные видны всем, кто в него зашёл.</span>
      <div className="quick-demo__row">
        <input className="input" value={name} onChange={(e) => setName(e.target.value)} placeholder="Имя или псевдоним" aria-label="Имя для демо-класса" maxLength={60} required />
        <button type="submit" className="button button--mango" disabled={busy}>{busy ? 'Загрузка…' : 'Попробовать'}</button>
      </div>
      {error && <p className="form-error" role="alert">{error}</p>}
    </form>
  )
}

function TeacherForm({ onTeacher }) {
  const [fresh, setFresh] = useState(false)
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const { busy, error, setError, send } = useSend()
  const submit = (event) => {
    event.preventDefault()
    if (fresh && password.length < 8) return setError(errorText('password_short'))
    send(fresh ? '/api/account/register' : '/api/account/login', fresh ? { name, email, password } : { email, password },
      (data) => onTeacher({ token: data.token, account: { name: data.name, email: data.email } }))
  }
  const typed = (set) => (e) => { set(e.target.value); setError('') }
  return (
    <>
      <form onSubmit={submit}>
        {fresh && <Field label="Как вас зовут" value={name} onChange={typed(setName)} autoComplete="name" maxLength={80} required placeholder="Например, Гульнара Сериковна" />}
        <Field label="Почта" type="email" value={email} onChange={typed(setEmail)} autoComplete="email" maxLength={120} required placeholder="name@mail.kz" />
        <Field label="Пароль" type="password" value={password} onChange={typed(setPassword)} minLength={fresh ? 8 : undefined} maxLength={128} required
          autoComplete={fresh ? 'new-password' : 'current-password'} help={fresh ? 'От 8 символов. Запишите его: письма для восстановления пока нет.' : undefined} />
        {error && <p className="form-error" role="alert">{error}</p>}
        <button type="submit" className="button button--primary button--block" disabled={busy}>
          {busy ? 'Загрузка…' : fresh ? 'Создать аккаунт' : 'Войти'}
        </button>
      </form>
      <button type="button" className="link-button login__swap" onClick={() => { setFresh(!fresh); setError('') }}>
        {fresh ? 'Уже есть аккаунт? Войти' : 'Впервые здесь? Зарегистрироваться'}
      </button>
    </>
  )
}

function TeacherDemo({ onTeacher }) {
  const { busy, error, send } = useSend()
  return (
    <div className="quick-demo">
      <b className="quick-demo__title">Хотите сначала посмотреть?</b>
      <span className="quick-demo__label">В демо-классе 12 выдуманных учеников с историей занятий.</span>
      <button type="button" className="button button--mango button--block" disabled={busy}
        onClick={() => send('/api/auth/teacher', { class_code: DEMO, pin: '1234' }, onTeacher)}>
        {busy ? 'Загрузка…' : 'Открыть демо-класс'}
      </button>
      {error && <p className="form-error" role="alert">{error}</p>}
    </div>
  )
}

const BENEFITS = [
  ['target', 'Сразу видно, кому из учеников нужна помощь и с какой темой'],
  ['pencil', 'Домашнее задание по частым ошибкам класса собирается само'],
  ['chart', 'Отчёт за неделю или четверть скачивается в Excel и PDF'],
]

export default function Login({ initialTab = 'student', invite, onStudent, onTeacher }) {
  const [tab, setTab] = useState(initialTab)
  const teacher = tab === 'teacher'
  return (
    <div className={teacher ? 'login-shell login-shell--teacher' : 'login-shell'}>
      <CityArt className="login-city" time="day" fit="xMidYMax slice" />
      <section className="login-intro">
        <div className="login-intro__top">
          <div className="login-wordmark">
            <span className="wordmark-badge">SU</span>
            <span>Speak Up</span>
          </div>
          <LangSwitch />
        </div>
        <div className="login-intro__content">
          <span className="login-intro__for">Английский для 5–9 классов</span>
          <h1>{teacher ? 'Видно, кто и на чём спотыкается' : 'Говори смелее по‑английски'}</h1>
          <p className="login-intro__lead">
            {teacher
              ? 'Ученики тренируют речь в приложении, а вы видите ошибки каждого и готовите урок по ним.'
              : 'Напиши мысль по-казахски или по-русски, собери её по-английски и скажи вслух.'}
          </p>
          {teacher ? (
            <ul className="benefits">
              {BENEFITS.map(([icon, text]) => <li key={text}><Icon name={icon} /><span>{text}</span></li>)}
            </ul>
          ) : <Example />}
        </div>
      </section>

      <section className="card login">
        <div className="tabs" role="tablist" aria-label="Кто входит">
          {[['student', 'Я ученик'], ['teacher', 'Я учитель']].map(([key, label]) => (
            <button key={key} type="button" role="tab" aria-selected={tab === key}
              className={tab === key ? 'tabs__item tabs__item--active' : 'tabs__item'} onClick={() => setTab(key)}>
              {label}
            </button>
          ))}
        </div>
        {teacher
          ? <><TeacherForm onTeacher={onTeacher} /><TeacherDemo onTeacher={onTeacher} /></>
          : <><StudentForm key={invite?.classCode} invite={invite} onStudent={onStudent} />{!invite && <StudentDemo onStudent={onStudent} />}</>}
      </section>
    </div>
  )
}
