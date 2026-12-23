import { useEffect, useRef, useState } from 'react'
import Screen from '../components/Screen.jsx'
import { Scene } from '../components/Art.jsx'
import { MicIcon } from '../components/icons.jsx'
import { api } from '../api.js'
import { tabStorage } from '../session.js'
import { errorText, t } from '../strings.js'
import { useSpeechRecognition } from '../speech.js'
import { plural } from '../format.js'

const ROOM_KEY = 'speakup.pair'
const POLL_MS = 1500

function Lobby({ onRoom, onSessionLost }) {
  const [cards, setCards] = useState(null)
  const [card, setCard] = useState(null)
  const [role, setRole] = useState(0)
  const [code, setCode] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    api('/api/pairs/cards').then(setCards).catch((err) => setError(errorText(err.code)))
  }, [])

  const run = async (path, body) => {
    setBusy(true)
    setError('')
    try {
      onRoom(await api(path, { method: 'POST', body }))
    } catch (err) {
      if (err.code === 'student_not_found') onSessionLost()
      else setError(errorText(err.code))
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <section className="card pair-join">
        <h2>У одноклассника уже есть код?</h2>
        <form className="composer__form" onSubmit={(e) => { e.preventDefault(); run('/api/pairs/join', { code }) }}>
          <input className="input pair-join__code" inputMode="numeric" maxLength={4} value={code} placeholder="4 цифры"
            onChange={(e) => setCode(e.target.value.replace(/\D/g, ''))} aria-label="Код пары" />
          <button type="submit" className="button button--primary" disabled={busy || code.length !== 4}>Войти в пару</button>
        </form>
      </section>

      <h2 className="section-title">Или создай пару и выбери ситуацию</h2>
      <p className="muted">Вы с одноклассником говорите по ролям и по очереди. Модератор подскажет, если возникнет пауза, и в конце разберёт ошибки.</p>
      {error && <p role="alert" className="form-error">{error}</p>}
      {!cards && !error && <p className="muted">{t('common.loading')}</p>}
      <div className="scenario-grid">
        {cards?.map((c) => (
          <div key={c.id} className={card === c.id ? 'scenario pair-card pair-card--on' : 'scenario pair-card'}>
            <button type="button" className="pair-card__pick" onClick={() => { setCard(c.id); setRole(0) }}>
              <div className="scenario__head"><Scene id={c.id} emoji={c.emoji} name={HOSTS[c.id]} /><span className="scenario__badge">8 реплик · пара</span></div>
              <span className="scenario__title">{c.title}</span>
              <span className="scenario__goal">{c.text}</span>
            </button>
            {card === c.id && (
              <div className="pair-card__roles">
                <span className="muted small">Моя роль:</span>
                {c.roles.map((r, i) => (
                  <button key={r} type="button" className={role === i ? 'segmented__item segmented__item--active' : 'segmented__item'} onClick={() => setRole(i)}>{r}</button>
                ))}
                <button type="button" className="button button--primary button--block" disabled={busy} onClick={() => run('/api/pairs', { card: c.id, role })}>
                  {busy ? 'Создаю…' : 'Создать пару'}
                </button>
              </div>
            )}
          </div>
        ))}
      </div>
    </>
  )
}

const HOSTS = { cafe: 'Tom', intro: 'Ben', shop: 'Lucy', directions: 'Jack', weekend: 'Aliya' }

function Review({ room, onAgain }) {
  const r = room.review
  return (
    <section className="card pair-review">
      <h2>Разбор от модератора</h2>
      <p className="pair-review__praise">{r.praise}</p>
      <div className="rapid-summary__stats">
        <div><strong>{r.lines}</strong><span>{plural(r.lines, ['твоя реплика', 'твои реплики', 'твоих реплик'])}</span></div>
        <div><strong>{r.words}</strong><span>{plural(r.words, ['английское слово', 'английских слова', 'английских слов'])}</span></div>
        <div><strong>{r.total_errors}</strong><span>{plural(r.total_errors, ['момент для работы', 'момента для работы', 'моментов для работы'])}</span></div>
      </div>
      {r.top_errors.map((e, i) => (
        <div key={i} className="pair-review__error">
          <span className={`tag tag--${e.category}`}>{t(`errors.${e.category}`)}</span>
          <p><span className="strike">{e.student_text}</span> → <b>{e.corrected}</b></p>
          <p className="muted small">{e.explanation_native}</p>
          {e.natural && e.natural !== e.corrected && <p className="small">Можно сказать: <b lang="en">{e.natural}</b></p>}
        </div>
      ))}
      <div className="rapid-summary__actions">
        <button type="button" className="button button--primary" onClick={onAgain}>Новая пара</button>
        <a className="button" href="#/">На главную</a>
      </div>
    </section>
  )
}

export default function Pair({ onSessionLost }) {
  const [room, setRoom] = useState(null)
  const [text, setText] = useState('')
  const [hints, setHints] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const recognition = useSpeechRecognition('en-US')
  const listRef = useRef(null)

  const open = (value) => {
    setRoom(value)
    if (value) tabStorage.setItem(ROOM_KEY, String(value.id))
    else tabStorage.removeItem(ROOM_KEY)
  }

  useEffect(() => {
    const saved = tabStorage.getItem(ROOM_KEY)
    if (saved) api(`/api/pairs/${saved}`).then(open).catch(() => open(null))
  }, [])

  // Опрос сервера, пока разговор не закончен.
  useEffect(() => {
    if (!room || room.status === 'done') return
    let active = true
    const id = setInterval(() => {
      api(`/api/pairs/${room.id}`).then((value) => { if (active) setRoom(value) }).catch(() => {})
    }, POLL_MS)
    return () => { active = false; clearInterval(id) }
  }, [room?.id, room?.status])

  const count = room?.messages.length
  useEffect(() => {
    listRef.current?.scrollTo({ top: listRef.current.scrollHeight, behavior: 'smooth' })
  }, [count])
  useEffect(() => setHints(false), [room?.step])

  const send = async (raw) => {
    const value = (raw ?? text).trim()
    if (!value || busy) return
    setBusy(true)
    setError('')
    try {
      setRoom(await api(`/api/pairs/${room.id}/say`, { method: 'POST', body: { text: value } }))
      setText('')
    } catch (err) {
      setError(errorText(err.code))
    } finally {
      setBusy(false)
    }
  }

  const finish = async () => {
    try {
      setRoom(await api(`/api/pairs/${room.id}/finish`, { method: 'POST' }))
    } catch (err) {
      setError(errorText(err.code))
    }
  }

  const mic = async () => {
    if (recognition.listening) return recognition.stop()
    const alternatives = await recognition.start()
    if (alternatives?.length) setText(alternatives[0])
  }

  if (!room) {
    return <Screen title="Диалог в паре" wide><Lobby onRoom={open} onSessionLost={onSessionLost} /></Screen>
  }

  if (room.status === 'waiting') {
    return (
      <Screen title="Диалог в паре" side={<Scene id={room.card.id} emoji={room.card.emoji} name={HOSTS[room.card.id]} />}>
        <section className="card pair-wait">
          <div className="art-band"><Scene id={room.card.id} emoji={room.card.emoji} name={HOSTS[room.card.id]} wide /></div>
          <h2>{room.card.title}</h2>
          <p>Скажи однокласснику этот код. Он вводит его в разделе «Диалог в паре».</p>
          <div className="pair-wait__code" aria-label={`Код пары ${room.code.split('').join(' ')}`}>{room.code}</div>
          <p className="muted">Твоя роль: <b>{room.role_name}</b>. Ждём второго участника…</p>
          <button type="button" className="link-button" onClick={async () => { await finish(); open(null) }}>Отменить</button>
        </section>
      </Screen>
    )
  }

  const done = room.status === 'done'
  return (
    <Screen title={room.card.title} wide actions={!done && <button type="button" className="link-button" onClick={finish}>Завершить</button>}>
      <div className="pair-head">
        <span>Ты — <b>{room.role_name}</b></span>
        <span>{room.partner} — <b>{room.partner_role_name}</b></span>
      </div>
      <div className="progress" aria-label={`Реплика ${Math.min(room.step + 1, room.total)} из ${room.total}`}>
        {Array.from({ length: room.total }, (_, i) => (
          <span key={i} className={i < room.step ? 'progress__seg progress__seg--done' : i === room.step && !done ? 'progress__seg progress__seg--now' : 'progress__seg'} />
        ))}
      </div>

      <div className="pair-layout">
        <div>
          <div className="chat pair-chat" ref={listRef}>
            {room.messages.map((m) => (
              <div key={m.id} className={m.moderator ? 'pair-mod' : `bubble bubble--${m.mine ? 'student' : 'ai'}${m.ok ? '' : ' bubble--rejected'}`}>
                {m.moderator ? <><b>Модератор</b> {m.text}</> : <>
                  {!m.mine && <small className="pair-author">{m.author}</small>}
                  <span lang="en">{m.text}</span>
                  {m.noted && <span className="bubble__note">{t('dialog.noted')}</span>}
                </>}
              </div>
            ))}
          </div>

          {done ? <Review room={room} onAgain={() => open(null)} /> : (
            <div className="composer">
              {room.my_turn ? (
                <>
                  <div className="composer__task"><span className="composer__task-label">Твоя очередь:</span> {room.goal}</div>
                  {hints ? (
                    <div className="pair-hints">
                      {room.hints.map((h) => <button key={h} type="button" className="example" onClick={() => setText(h)} lang="en">{h}</button>)}
                    </div>
                  ) : <button type="button" className="button hint-button" onClick={() => setHints(true)}>{t('dialog.hint')}</button>}
                  <div className="composer__main">
                    {recognition.supported && (
                      <button type="button" className={recognition.listening ? 'mic mic--small mic--on' : 'mic mic--small'} onClick={mic} disabled={busy}
                        aria-label={recognition.listening ? t('speech.micStop') : t('speech.micStart')}>
                        <span className="mic__icon"><MicIcon size={28} /></span>
                      </button>
                    )}
                  </div>
                  {recognition.listening && <p className="speak__interim" lang="en">{recognition.interim || t('speech.micStop')}</p>}
                  <form className="composer__form" onSubmit={(e) => { e.preventDefault(); send() }}>
                    <input className="input" value={text} onChange={(e) => setText(e.target.value)} lang="en" maxLength={300}
                      autoComplete="off" placeholder={t('dialog.inputPlaceholder')} autoFocus />
                    <button type="submit" className="button button--primary" disabled={busy || !text.trim()}>{t('dialog.send')}</button>
                  </form>
                </>
              ) : (
                <p className="pair-waiting" role="status"><span className="live__dot" /> Сейчас говорит {room.waiting_for}. Прочитай реплику и подумай, что ответишь.</p>
              )}
              {error && <p role="alert" className="form-error">{error}</p>}
            </div>
          )}
        </div>

        <aside className="card pair-tasks">
          <div className="pair-tasks__art"><Scene id={room.card.id} emoji={room.card.emoji} name={HOSTS[room.card.id]} /></div>
          <h3>Мои задачи</h3>
          <ol>
            {room.my_tasks.map((task, i) => <li key={i} className={task.done ? 'pair-tasks__done' : ''}>{task.done ? '✓ ' : ''}{task.goal}</li>)}
          </ol>
        </aside>
      </div>
    </Screen>
  )
}
