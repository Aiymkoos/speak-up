import { useEffect, useRef, useState } from 'react'
import Screen from '../components/Screen.jsx'
import HintLadder from '../components/HintLadder.jsx'
import DialogReview from '../components/DialogReview.jsx'
import Confetti from '../components/Confetti.jsx'
import { MicIcon, SpeakerIcon } from '../components/icons.jsx'
import { api } from '../api.js'
import { errorText, t } from '../strings.js'
import { speak, ttsSupported, useSpeechRecognition } from '../speech.js'

const IDLE_NUDGE_MS = 12000

// Режим 2 «Разговор»: выбор ситуации -> диалог с лестницей подсказок -> разбор.
export default function DialogPage({ student, onSessionLost }) {
  const [scenarios, setScenarios] = useState(null)
  const [error, setError] = useState('')
  const [starting, setStarting] = useState(null)

  const [session, setSession] = useState(null) // { dialog_id, scenario, total_steps }
  const [messages, setMessages] = useState([]) // { role, text, noted }
  const [step, setStep] = useState(0)
  const [stepGoal, setStepGoal] = useState('')
  const [misses, setMisses] = useState(0)
  const [hint, setHint] = useState(null)
  const [text, setText] = useState('')
  const [sending, setSending] = useState(false)
  const [done, setDone] = useState(false)
  const [review, setReview] = useState(null)
  const [nudge, setNudge] = useState(false)
  const [sound, setSound] = useState(true)

  const recognition = useSpeechRecognition('en-US')
  const listRef = useRef(null)
  const idleRef = useRef(null)

  const loadScenarios = () => {
    setError('')
    api('/api/scenarios')
      .then(setScenarios)
      .catch((err) => setError(errorText(err.code)))
  }
  useEffect(loadScenarios, [])

  useEffect(() => {
    listRef.current?.scrollTo({ top: listRef.current.scrollHeight, behavior: 'smooth' })
  }, [messages, sending])

  // Ученик молчит после реплики персонажа — мягко подсвечиваем кнопку подсказки.
  const resetIdle = () => {
    setNudge(false)
    clearTimeout(idleRef.current)
    idleRef.current = setTimeout(() => setNudge(true), IDLE_NUDGE_MS)
  }
  useEffect(() => () => clearTimeout(idleRef.current), [])

  const fail = (err) => {
    if (err.code === 'student_not_found') onSessionLost()
    else setError(errorText(err.code))
  }

  const say = (line) => {
    if (sound && ttsSupported) speak(line, 0.95)
  }

  const begin = async (scenarioId) => {
    setStarting(scenarioId)
    setError('')
    try {
      const data = await api('/api/dialog/start', {
        method: 'POST',
        body: { student_id: student.student_id, scenario_id: scenarioId, level: student.level },
      })
      setSession(data)
      setMessages([{ role: 'ai', text: data.ai_line }])
      setStep(0)
      setStepGoal(data.step_goal)
      setMisses(0)
      setHint(null)
      setText('')
      setDone(false)
      setReview(null)
      say(data.ai_line)
      resetIdle()
    } catch (err) {
      fail(err)
    } finally {
      setStarting(null)
    }
  }

  const send = async (raw) => {
    const value = (raw ?? text).trim()
    if (!value || sending || done) return
    clearTimeout(idleRef.current)
    setNudge(false)
    setText('')
    setError('')
    const history = messages.map((m) => ({ role: m.role, text: m.text }))
    setMessages((list) => [...list, { role: 'student', text: value }])
    setSending(true)
    try {
      const data = await api('/api/dialog/turn', {
        method: 'POST',
        body: { dialog_id: session.dialog_id, step_index: step, student_text: value, level: student.level, misses, history },
      })
      setMessages((list) => {
        const copy = [...list]
        copy[copy.length - 1] = { ...copy[copy.length - 1], noted: data.errors.length > 0 }
        return [...copy, { role: 'ai', text: data.reply }]
      })
      if (data.step_index !== step) {
        setHint(null)
        setMisses(0)
      } else {
        setMisses((n) => n + 1)
      }
      setStep(data.step_index)
      setStepGoal(data.step_goal || '')
      setDone(data.done)
      say(data.reply)
      if (!data.done) resetIdle()
    } catch (err) {
      setMessages((list) => list.slice(0, -1))
      setText(value)
      fail(err)
    } finally {
      setSending(false)
    }
  }

  const nextHint = async () => {
    const level = Math.min((hint?.hint_level || 0) + 1, 4)
    resetIdle()
    try {
      setHint(await api('/api/dialog/hint', { method: 'POST', body: { dialog_id: session.dialog_id, step_index: step, hint_level: level } }))
    } catch (err) {
      fail(err)
    }
  }

  const toggleMic = async () => {
    if (recognition.listening) {
      recognition.stop()
      return
    }
    clearTimeout(idleRef.current)
    setNudge(false)
    window.speechSynthesis?.cancel()
    const alternatives = await recognition.start()
    if (alternatives?.length) await send(alternatives[0])
    else resetIdle()
  }

  const openReview = async () => {
    try {
      setReview(await api('/api/dialog/review', { method: 'POST', body: { dialog_id: session.dialog_id } }))
    } catch (err) {
      fail(err)
    }
  }

  const leave = () => {
    clearTimeout(idleRef.current)
    window.speechSynthesis?.cancel()
    setSession(null)
    setReview(null)
  }

  // --- выбор ситуации ---
  if (!session) {
    return (
      <Screen title={t('modes.dialog.title')}>
        <h2 className="section-title">{t('dialog.title')}</h2>
        {error && (
          <div className="notice notice--error">
            <span>{error}</span>
            <button type="button" className="button" onClick={loadScenarios}>{t('common.retry')}</button>
          </div>
        )}
        {!scenarios && !error && <p className="muted">{t('common.loading')}</p>}
        {scenarios && (
          <div className="scenario-grid">
            {scenarios.map((s) => (
              <button key={s.id} type="button" className="scenario" onClick={() => begin(s.id)} disabled={Boolean(starting)}>
                <span className="scenario__title">{s.title}</span>
                <span className="scenario__goal">{s.goal}</span>
                <span className="scenario__role">
                  {t('dialog.role')}: {s.character}, {s.ai_role.toLowerCase()}
                </span>
                {starting === s.id && <span className="scenario__role">{t('dialog.starting')}</span>}
              </button>
            ))}
          </div>
        )}
      </Screen>
    )
  }

  const { scenario } = session

  // --- разбор ---
  if (review) {
    return (
      <Screen title={`${t('dialog.review')} · ${scenario.title}`} back={null} actions={<button type="button" className="link-button" onClick={leave}>{t('common.back')}</button>}>
        <DialogReview review={review} onAgain={() => begin(scenario.id)} onOther={leave} />
      </Screen>
    )
  }

  // --- разговор ---
  const soundToggle = ttsSupported && (
    <button type="button" className="link-button" onClick={() => setSound((v) => !v)} aria-pressed={sound}>
      {sound ? t('dialog.soundOn') : t('dialog.soundOff')}
    </button>
  )

  return (
    <Screen title={scenario.title} back={null} actions={soundToggle}>
      <div className="chat-head">
        <div className="avatar" aria-hidden="true">{scenario.character.replace('Mr. ', '').charAt(0)}</div>
        <div>
          <div className="chat-head__name">{scenario.character}</div>
          <div className="muted small">{scenario.goal}</div>
        </div>
      </div>

      <div className="progress" aria-label={t('dialog.step', { n: Math.min(step + 1, session.total_steps), total: session.total_steps })}>
        {Array.from({ length: session.total_steps }, (_, i) => (
          <span key={i} className={i < step ? 'progress__seg progress__seg--done' : i === step && !done ? 'progress__seg progress__seg--now' : 'progress__seg'} />
        ))}
      </div>

      <div className="chat" ref={listRef}>
        {messages.map((m, i) => (
          <div key={i} className={`bubble bubble--${m.role}`}>
            <span>{m.text}</span>
            {m.role === 'ai' && ttsSupported && (
              <button type="button" className="icon-button" onClick={() => speak(m.text, 0.95)} aria-label={t('speech.listen')}>
                <SpeakerIcon size={16} />
              </button>
            )}
            {m.noted && <span className="bubble__note">{t('dialog.noted')}</span>}
          </div>
        ))}
        {sending && <div className="bubble bubble--ai bubble--typing">{t('dialog.typing', { name: scenario.character })}</div>}
      </div>

      {error && <div className="notice notice--error">{error}</div>}

      {done ? (
        <div className="dialog-done">
          <p className="success">
            <Confetti />
            {t('dialog.finished')}
          </p>
          <button type="button" className="button button--primary button--block" onClick={openReview}>
            {t('dialog.toReview')}
          </button>
        </div>
      ) : (
        <div className="composer">
          <div className="composer__task">
            <span className="composer__task-label">{t('dialog.nowTask')}:</span> {stepGoal}
          </div>

          {hint && <HintLadder key={`${step}-${hint.hint_level}`} hint={hint} onUse={(value) => setText(value)} />}

          <div className="composer__main">
            <button
              type="button"
              className={nudge ? 'button hint-button hint-button--nudge' : 'button hint-button'}
              onClick={nextHint}
              disabled={hint?.hint_level === 4 || sending}
            >
              {nudge && !hint ? t('dialog.hintNudge') : t('dialog.hint')}
              {hint && <span className="hint-button__count">{hint.hint_level}/4</span>}
            </button>

            {recognition.supported && (
              <button
                type="button"
                className={recognition.listening ? 'mic mic--small mic--on' : 'mic mic--small'}
                onClick={toggleMic}
                disabled={sending}
                aria-pressed={recognition.listening}
                aria-label={recognition.listening ? t('speech.micStop') : t('speech.micStart')}
              >
                <span className="mic__icon">
                  <MicIcon size={30} />
                </span>
              </button>
            )}
          </div>
          {recognition.listening && <p className="speak__interim">{recognition.interim || t('speech.micStop')}</p>}
          {recognition.error && <p className="form-error">{t(`speech.errors.${recognition.error}`).startsWith('speech.') ? t('speech.retry') : t(`speech.errors.${recognition.error}`)}</p>}

          <form
            className="composer__form"
            onSubmit={(e) => {
              e.preventDefault()
              send()
            }}
          >
            <input
              className="input"
              value={text}
              onChange={(e) => {
                setText(e.target.value)
                resetIdle()
              }}
              placeholder={t('dialog.inputPlaceholder')}
              lang="en"
              autoComplete="off"
              maxLength={300}
            />
            <button type="submit" className="button button--primary" disabled={sending || !text.trim()}>
              {t('dialog.send')}
            </button>
          </form>

          <button type="button" className="link-button composer__leave" onClick={leave}>
            {t('dialog.leave')}
          </button>
        </div>
      )}
    </Screen>
  )
}
