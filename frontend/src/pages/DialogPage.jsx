import { useEffect, useRef, useState } from 'react'
import Wave from '../components/Wave.jsx'
import Screen from '../components/Screen.jsx'
import HintLadder from '../components/HintLadder.jsx'
import DialogReview from '../components/DialogReview.jsx'
import Confetti from '../components/Confetti.jsx'
import SpeakPal from '../components/SpeakPal.jsx'
import Care from '../components/Care.jsx'
import { recordProgress } from '../progress.js'
import { MicIcon, SpeakerIcon } from '../components/icons.jsx'
import { api } from '../api.js'
import { clearDraft, loadDraft, saveDraft, tabStorage } from '../session.js'
import { errorText, t } from '../strings.js'
import { getLang, lowerFirst } from '../i18n/index.js'
import { speak, ttsSupported, useSpeechRecognition } from '../speech.js'
import { useLessonScenarios } from '../components/Lesson.jsx'

const IDLE_NUDGE_MS = 12000

const SCENARIO_META = {
  intro: { emoji: '👋', badge: '5 реплик · Знакомство', accent: 'teal' },
  cafe: { emoji: '🍔', badge: '5 реплик · Еда и заказ', accent: 'mango' },
  school: { emoji: '🎒', badge: '4 реплики · Учёба', accent: 'blue' },
  shop: { emoji: '👕', badge: '4 реплики · Покупки', accent: 'coral' },
  directions: { emoji: '🗺️', badge: '4 реплики · В городе', accent: 'mint' },
  airport: { emoji: '✈️', badge: '4 реплики · Путешествие', accent: 'sky' },
}

export default function DialogPage({ student, onSessionLost }) {
  const [scenarios, setScenarios] = useState(null)
  const [error, setError] = useState('')
  const [starting, setStarting] = useState(null)

  // Перезагрузка страницы не обрывает начатый разговор.
  const [draft] = useState(() => (tabStorage.getItem('speakup.scene') ? null : loadDraft('dialog', student)))
  const [session, setSession] = useState(draft?.session || null)
  const [messages, setMessages] = useState(draft?.messages || [])
  const [step, setStep] = useState(draft?.step || 0)
  const [stepGoal, setStepGoal] = useState(draft?.stepGoal || '')
  const [misses, setMisses] = useState(draft?.misses || 0)
  const [care, setCare] = useState(draft?.care || false)
  const [hint, setHint] = useState(null)
  const hintRef = useRef(null)
  const [text, setText] = useState('')
  const [sending, setSending] = useState(false)
  const [done, setDone] = useState(draft?.done || false)
  const [earned, setEarned] = useState(false)
  const [review, setReview] = useState(null)
  const [nudge, setNudge] = useState(false)
  const [sound, setSound] = useState(true)
  const [topic, setTopic] = useState('')
  const [mine, setMine] = useState([])
  const [making, setMaking] = useState(false)
  const [offer, setOffer] = useState(null)

  const recognition = useSpeechRecognition('en-US')
  const lessonIds = useLessonScenarios()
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
    api('/api/dialog/custom').then(setMine).catch(() => {})
  }, [])

  // Своя тема: сервер собирает ролевой диалог по теме ученика и сразу его запускает.
  // Своя тема. Если ИИ недоступен, сначала честно показываем, какой диалог получится.
  const createTopic = async (text, pack) => {
    setMaking(true)
    setError('')
    try {
      const scenario = await api('/api/dialog/custom', { method: 'POST', body: { topic: text, level: student.level, pack } })
      setMine((list) => [scenario, ...list.filter((s) => s.id !== scenario.id)].slice(0, 6))
      setTopic('')
      setOffer(null)
      await begin(scenario.id)
    } catch (err) {
      fail(err)
    } finally {
      setMaking(false)
    }
  }

  const makeTopic = async (value, example = false) => {
    const text = (value ?? topic).trim()
    if (text.length < 3 || making) return
    if (example) return createTopic(text)
    setMaking(true)
    setError('')
    try {
      const preview = await api('/api/dialog/custom/preview', { method: 'POST', body: { topic: text } })
      setMaking(false)
      setCare(preview.source === 'care')
      if (preview.source === 'care') return
      if (preview.source === 'llm') return createTopic(text)
      setOffer({ topic: text, ...preview })
    } catch (err) {
      fail(err)
      setMaking(false)
    }
  }

  useEffect(() => {
    listRef.current?.scrollTo({ top: listRef.current.scrollHeight, behavior: 'smooth' })
  }, [messages, sending])

  const resetIdle = () => {
    setNudge(false)
    clearTimeout(idleRef.current)
    idleRef.current = setTimeout(() => setNudge(true), IDLE_NUDGE_MS)
  }
  useEffect(() => () => clearTimeout(idleRef.current), [])

  const hinting = useRef(false)
  // Итоги разговора для разбора: без общей базы сервер помнит только часть реплик.
  const seen = useRef(draft?.seen || { errors: [], turns: 0, hints_used: 0 })

  useEffect(() => {
    if (sending) return // реплика без ответа: сохраним вместе с ответом
    if (!session) clearDraft('dialog')
    else saveDraft('dialog', student, { session, messages: messages.map(({ translating, ...m }) => m), step, stepGoal, misses, done, care, seen: seen.current })
  }, [session, messages, step, stepGoal, misses, done, care, sending])
  // Законченный разговор после ухода с экрана не возвращаем.
  const finished = useRef(false)
  finished.current = done
  useEffect(() => () => { if (finished.current) clearDraft('dialog') }, [])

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
      seen.current = { errors: [], turns: 0, hints_used: 0 }
      setSession(data)
      setMessages([{ role: 'ai', text: data.ai_line }])
      setStep(0)
      setStepGoal(data.step_goal)
      setMisses(0)
      setCare(false)
      setHint(null)
      setText('')
      setDone(false)
      setEarned(false)
      setReview(null)
      say(data.ai_line)
      resetIdle()
    } catch (err) {
      fail(err)
    } finally {
      setStarting(null)
    }
  }

  useEffect(()=>{
    const scene=tabStorage.getItem('speakup.scene')
    if (scene && (SCENARIO_META[scene] || scene.startsWith('custom-'))) {
      tabStorage.removeItem('speakup.scene')
      begin(scene)
    }
  },[])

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
        body: { dialog_id: session.dialog_id, step_index: step, student_text: value, level: student.level, misses: Math.min(misses, 20), history: history.slice(-40) },
      })
      seen.current.errors = [...seen.current.errors, ...data.errors].slice(-60)
      seen.current.turns += 1
      setMessages((list) => {
        const copy = [...list]
        copy[copy.length - 1] = { ...copy[copy.length - 1], noted: data.errors.length > 0 }
        return [...copy, { role: 'ai', text: data.reply }]
      })
      setCare(data.care)
      if (data.care) setHint(null)
      else if (data.step_index !== step) {
        setHint(null)
        setMisses(0)
      } else {
        setMisses((n) => n + 1)
      }
      setStep(data.step_index)
      setStepGoal(data.step_goal || '')
      setDone(data.done)
      if (data.done) setEarned(recordProgress(student, 'dialogs', session.dialog_id))
      if (!data.care) say(data.reply) // тревожный ответ не озвучиваем: рядом одноклассники
      if (!data.done && !data.care) resetIdle()
    } catch (err) {
      setMessages((list) => list.slice(0, -1))
      setText(value)
      fail(err)
    } finally {
      setSending(false)
    }
  }

  // Перевод реплики персонажа по нажатию: ученик сначала пробует понять сам.
  const translate = async (index) => {
    const patch = (value) => setMessages((list) => list.map((m, i) => (i === index ? { ...m, ...value } : m)))
    patch({ translating: true })
    try {
      const data = await api('/api/dialog/translate', { method: 'POST', body: { dialog_id: session.dialog_id, text: messages[index].text, lang: getLang() } })
      patch({ ru: data.text, translating: false })
    } catch {
      patch({ ru: 'Перевод сейчас недоступен.', translating: false })
    }
  }

  const nextHint = async () => {
    if (hinting.current) return
    hinting.current = true
    const level = Math.min((hint?.hint_level || 0) + 1, 4)
    resetIdle()
    try {
      setHint(await api('/api/dialog/hint', { method: 'POST', body: { dialog_id: session.dialog_id, step_index: step, hint_level: level } }))
      seen.current.hints_used += 1
      setTimeout(() => hintRef.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' }), 50)
    } catch (err) {
      fail(err)
    } finally {
      hinting.current = false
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
      setReview(await api('/api/dialog/review', { method: 'POST', body: { dialog_id: session.dialog_id, ...seen.current } }))
    } catch (err) {
      fail(err)
    }
  }

  const leave = () => {
    clearTimeout(idleRef.current)
    window.speechSynthesis?.cancel()
    setSession(null)
    setReview(null)
    setCare(false)
    setError('')
  }

  if (!session) {
    return (
      <Screen title={t('modes.dialog.title')}>
        <div className="scenarios-intro">
          <h2 className="section-title">{t('dialog.title')}</h2>
          <p className="muted">
            В каждой ситуации 4–5 коротких реплик. Если не знаешь, что ответить — нажимай <b>«Подсказка»</b>, она откроет фразу по шагам.
          </p>
        </div>

        {error && (
          <div className="notice notice--error">
            <span>{error}</span>
            <button type="button" className="button" onClick={loadScenarios}>{t('common.retry')}</button>
          </div>
        )}
        <section className="topic-maker card">
          <div className="topic-maker__head">
            <span className="topic-maker__icon" aria-hidden="true">✍️</span>
            <div>
              <h3>Своя тема</h3>
              <p className="muted small">Напиши, о чём хочешь поговорить, по-русски или по-казахски. Соберём диалог с подсказками.</p>
            </div>
          </div>
          <form className="composer__form" onSubmit={(e) => { e.preventDefault(); makeTopic() }}>
            <input className="input" value={topic} maxLength={120} onChange={(e) => { setTopic(e.target.value); setOffer(null) }}
              placeholder="Например: обсуждаем любимую игру" aria-label="Тема разговора" />
            <button type="submit" className="button button--primary" disabled={making || topic.trim().length < 3}>
              {making ? 'Ищу…' : 'Поговорить'}
            </button>
          </form>
          {care && <Care />}
          {offer && (
            <div className="topic-offer" role="status">
              {offer.source === 'pack' ? (
                <>
                  <p>Готового диалога именно про «{offer.topic}» пока нет. Самый похожий:</p>
                  <p className="topic-offer__pick"><span aria-hidden="true">{offer.emoji}</span> <b>{offer.title}</b> — {offer.goal}</p>
                  <div className="topic-offer__actions">
                    <button type="button" className="button button--primary" disabled={making} onClick={() => createTopic(offer.topic, offer.pack)}>Начать «{offer.title}»</button>
                    <button type="button" className="button" disabled={making} onClick={() => createTopic(offer.topic, 'generic')}>Общий разговор на мою тему</button>
                    <button type="button" className="link-button" onClick={() => setOffer(null)}>Изменить тему</button>
                  </div>
                </>
              ) : (
                <>
                  <p>Готового диалога про «{offer.topic}» пока нет. Можно поговорить на эту тему в общем разговоре: собеседница спросит твоё мнение, причину и опыт.</p>
                  <div className="topic-offer__actions">
                    <button type="button" className="button button--primary" disabled={making} onClick={() => createTopic(offer.topic, 'generic')}>Начать общий разговор</button>
                    <button type="button" className="link-button" onClick={() => setOffer(null)}>Изменить тему</button>
                  </div>
                </>
              )}
            </div>
          )}
          <div className="topic-maker__examples">
            <span className="muted small">Готовые темы:</span>
            {['обсуждаем любимую игру', 'покупаем билет на поезд в Астану', 'рассказываю про питомца', 'планы на выходные'].map((ex) => (
              <button key={ex} type="button" className="example" onClick={() => makeTopic(ex, true)} disabled={making}>{ex}</button>
            ))}
          </div>
          {mine.length > 0 && (
            <div className="topic-maker__mine">
              <span className="muted small">Мои темы:</span>
              {mine.map((m) => (
                <button key={m.id} type="button" className="link-button" onClick={() => begin(m.id)} disabled={Boolean(starting)}>
                  {m.emoji || '💬'} {m.title}
                </button>
              ))}
            </div>
          )}
        </section>

        {!scenarios && !error && <p className="muted">{t('common.loading')}</p>}
        {scenarios && (
          <div className="scenario-grid">
            {[...scenarios].sort((a, b) => lessonIds.includes(b.id) - lessonIds.includes(a.id)).map((s) => {
              const meta = SCENARIO_META[s.id] || { emoji: '💬', badge: 'Диалог', accent: 'teal' }
              return (
                <button
                  key={s.id}
                  type="button"
                  className={`scenario scenario--${meta.accent}`}
                  onClick={() => begin(s.id)}
                  disabled={Boolean(starting)}
                >
                  <div className="scenario__head">
                    <span className="scenario__emoji" aria-hidden="true">{meta.emoji}</span>
                    <span className="scenario__badge">{lessonIds.includes(s.id) ? '📘 По теме урока' : meta.badge}</span>
                  </div>
                  <span className="scenario__title">{s.title}</span>
                  <span className="scenario__goal">{s.goal}</span>
                  <span className="scenario__role">
                    {t('dialog.role')}: <b>{s.character}</b> ({lowerFirst(s.ai_role)})
                  </span>
                  {starting === s.id && <span className="scenario__starting">{t('dialog.starting')}</span>}
                </button>
              )
            })}
          </div>
        )}
      </Screen>
    )
  }

  const { scenario } = session
  const meta = SCENARIO_META[scenario.id] || { emoji: scenario.emoji || '💬' }

  if (review) {
    return (
      <Screen
        title={`${t('dialog.review')} · ${scenario.title}`}
        back={null}
        actions={<button type="button" className="link-button" onClick={leave}>{t('common.back')}</button>}
      >
        <DialogReview review={review} onAgain={() => begin(scenario.id)} onOther={leave} />
      </Screen>
    )
  }

  const soundToggle = ttsSupported && (
    <button type="button" className="link-button" onClick={() => setSound((v) => !v)} aria-pressed={sound}>
      {sound ? t('dialog.soundOn') : t('dialog.soundOff')}
    </button>
  )

  return (
    <Screen title={scenario.title} back={null} actions={soundToggle}>
      <div className="chat-head">
        <div className="avatar" aria-hidden="true">{meta.emoji}</div>
        <div>
          <div className="chat-head__name">{scenario.character} · {scenario.ai_role}</div>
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
            <span lang={m.role === 'ai' ? 'en' : undefined}>{m.text}</span>
            {m.role === 'ai' && ttsSupported && (
              <button type="button" className="icon-button" onClick={() => speak(m.text, 0.95)} aria-label={t('speech.listen')}>
                <SpeakerIcon size={16} />
              </button>
            )}
            {m.role === 'ai' && (
              m.ru
                ? <span className="bubble__ru">{m.ru}</span>
                : <button type="button" className="bubble__translate" onClick={() => translate(i)} disabled={m.translating}>
                    {m.translating ? 'Перевожу…' : 'Перевод'}
                  </button>
            )}
            {m.noted && <span className="bubble__note">{t('dialog.noted')}</span>}
          </div>
        ))}
        {sending && <div className="bubble bubble--ai bubble--typing">{t('dialog.typing', { name: scenario.character })}</div>}
      </div>

      {error && <div className="notice notice--error">{error}</div>}
      {care && <Care />}

      {done ? (
        <div className="dialog-done">
          <p className="success">
            <Confetti />
            {t('dialog.finished')}
          </p>
          <div className="achievement"><SpeakPal mood="celebrate" /><div><strong>Вот это разговор!</strong><p>{earned ? '+20 очков в твою коллекцию' : 'Ты дошёл до конца диалога.'}</p></div><span aria-hidden="true">✦</span></div>
          <button type="button" className="button button--primary button--block" onClick={openReview}>
            {t('dialog.toReview')}
          </button>
        </div>
      ) : (
        <div className="composer">
          <div className="composer__task">
            <span className="composer__task-label">Твоя задача:</span> {stepGoal}
            {misses > 0 && <span role="status"> · Ответ пока не подходит. {misses > 1 ? 'Открой подсказку и попробуй по образцу.' : 'Попробуй ещё раз.'}</span>}
          </div>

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

          {recognition.listening && <Wave active/>}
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


          {hint && <div ref={hintRef}><HintLadder key={`${step}-${hint.hint_level}`} hint={hint} onUse={(value) => setText(value)} /></div>}

          <button type="button" className="link-button composer__leave" onClick={leave}>
            {t('dialog.leave')}
          </button>
        </div>
      )}
    </Screen>
  )
}
