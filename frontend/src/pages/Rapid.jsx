import { useEffect, useRef, useState } from 'react'
import Screen from '../components/Screen.jsx'
import { ModeSide, ModeArt, Scene } from '../components/Art.jsx'
import Care from '../components/Care.jsx'
import Wave from '../components/Wave.jsx'
import { MicIcon, SpeakerIcon } from '../components/icons.jsx'
import { lowerFirst } from '../i18n/index.js'
import { api } from '../api.js'
import { errorText, t } from '../strings.js'
import { plural } from '../format.js'
import { speak, ttsSupported, useSpeechRecognition } from '../speech.js'

const seconds = (ms) => (ms / 1000).toFixed(1).replace('.', ',')

function Countdown({ left, total }) {
  const share = Math.max(0, left) / total
  const r = 44
  const length = 2 * Math.PI * r
  return (
    <div className={left <= 2000 ? 'countdown countdown--hurry' : 'countdown'} role="timer" aria-label={`Осталось ${Math.ceil(left / 1000)} секунд`}>
      <svg viewBox="0 0 100 100" aria-hidden="true">
        <circle cx="50" cy="50" r={r} className="countdown__track" />
        <circle cx="50" cy="50" r={r} className="countdown__bar" strokeDasharray={length} strokeDashoffset={length * (1 - share)} />
      </svg>
      <span>{Math.max(0, Math.ceil(left / 1000))}</span>
    </div>
  )
}

export default function Rapid({ student, onSessionLost }) {
  const recognition = useSpeechRecognition('en-US')
  const [phase, setPhase] = useState('intro')
  const [round, setRound] = useState(null)
  const [index, setIndex] = useState(0)
  const [left, setLeft] = useState(0)
  const [started, setStarted] = useState(false) // ученик начал отвечать
  const [text, setText] = useState('')
  const [feedback, setFeedback] = useState(null)
  const [results, setResults] = useState([])
  const [error, setError] = useState('')
  const [sound, setSound] = useState(ttsSupported)
  const [voice, setVoice] = useState(recognition.supported)
  const [busy, setBusy] = useState(false)

  const shownAt = useRef(0)
  const reaction = useRef(null)
  const timer = useRef(null)
  const active = useRef(true)

  useEffect(() => () => {
    active.current = false
    clearInterval(timer.current)
    window.speechSynthesis?.cancel()
  }, [])

  const fail = (err) => {
    if (err.code === 'student_not_found') onSessionLost()
    else setError(errorText(err.code))
  }

  const markStart = () => {
    if (reaction.current == null && shownAt.current) {
      reaction.current = Math.round(performance.now() - shownAt.current)
      setStarted(true)
    }
  }

  // Первое распознанное слово = ученик начал говорить.
  useEffect(() => {
    if (recognition.interim) markStart()
  }, [recognition.interim])

  const submit = async (value, item) => {
    clearInterval(timer.current)
    setBusy(true)
    try {
      const data = await api('/api/rapid/answer', {
        method: 'POST',
        body: { scenario_id: item.scenario_id, step_index: item.step_index, text: value.trim(), reaction_ms: reaction.current, seconds: round.seconds },
      })
      if (!active.current) return
      setFeedback({ ...data, answer: value.trim() })
      setResults((list) => [...list, data])
      setPhase('feedback')
    } catch (err) {
      fail(err)
    } finally {
      setBusy(false)
    }
  }

  const listen = async (item) => {
    window.speechSynthesis?.cancel()
    const alternatives = await recognition.start()
    if (!active.current) return
    if (alternatives?.length) await submit(alternatives[0], item)
  }

  const ask = (data, i) => {
    const item = data.items[i]
    setIndex(i)
    setPhase('ask')
    setText('')
    setStarted(false)
    setFeedback(null)
    setError('')
    reaction.current = null
    shownAt.current = 0
    setLeft(data.seconds * 1000)
    const go = () => {
      if (!active.current) return
      shownAt.current = performance.now()
      clearInterval(timer.current)
      timer.current = setInterval(() => {
        const rest = data.seconds * 1000 - (performance.now() - shownAt.current)
        setLeft(rest)
        if (rest <= 0) clearInterval(timer.current)
      }, 100)
      if (voice && recognition.supported) listen(item)
    }
    if (sound) speak(item.line, 0.95, go)
    else go()
  }

  const begin = async () => {
    setError('')
    setBusy(true)
    try {
      const data = await api(`/api/rapid/round?level=${student.level}`)
      setRound(data)
      setResults([])
      ask(data, 0)
    } catch (err) {
      fail(err)
    } finally {
      setBusy(false)
    }
  }

  const next = () => {
    if (index + 1 < round.items.length) ask(round, index + 1)
    else setPhase('summary')
  }

  const skip = () => {
    recognition.stop()
    submit('', round.items[index])
  }

  const toggles = (
    <div className="rapid__toggles">
      {ttsSupported && (
        <button type="button" className="link-button" aria-pressed={sound} onClick={() => setSound((v) => !v)}>
          {sound ? 'Озвучка: вкл' : 'Озвучка: выкл'}
        </button>
      )}
      {recognition.supported && (
        <button type="button" className="link-button" aria-pressed={voice} onClick={() => setVoice((v) => !v)}>
          {voice ? 'Отвечаю голосом' : 'Отвечаю текстом'}
        </button>
      )}
    </div>
  )

  if (phase === 'intro' || !round) {
    return (
      <Screen title="Быстрый ответ" actions={toggles} side={<ModeSide path="/rapid" name="Tom" />}>
        <section className="rapid-intro card">
          <div className="art-band art-band--sun"><ModeArt path="/rapid" /></div>
          <h2>Быстрый ответ</h2>
          <p>
            Собеседник скажет реплику, а у тебя будет <b>{student.level === 'A1' ? 7 : student.level === 'B1' ? 5 : 6} секунд</b>, чтобы начать отвечать.
            Не переводи в голове с русского или казахского. Скажи первое, что подходит по ситуации, пусть даже просто.
          </p>
          <ul className="rapid-intro__rules">
            <li>8 реплик из разных ситуаций</li>
            <li>Засчитывается, если ты начал вовремя и ответил по теме</li>
            <li>После каждого ответа будет образец</li>
          </ul>
          {!recognition.supported && <p className="muted small">В этом браузере нет распознавания речи, поэтому отвечай текстом. Таймер остановится на первой букве.</p>}
          {error && <p role="alert" className="form-error">{error}</p>}
          <button type="button" className="button button--primary button--block" onClick={begin} disabled={busy}>
            {busy ? t('common.loading') : 'Начать раунд'}
          </button>
        </section>
      </Screen>
    )
  }

  if (phase === 'summary') {
    const inTime = results.filter((r) => r.in_time).length
    const good = results.filter((r) => r.ok && r.in_time).length
    const times = results.map((r) => r.reaction_ms).filter((v) => v != null)
    const avg = times.length ? times.reduce((a, b) => a + b, 0) / times.length : null
    const xp = results.reduce((sum, r) => sum + r.xp, 0)
    return (
      <Screen title="Итоги раунда" side={<ModeSide path="/rapid" name="Tom" mood="talk" />}>
        <section className="rapid-summary card">
          <h2>{good >= 6 ? 'Отличная скорость!' : good >= 3 ? 'Хороший темп!' : 'Разогрев засчитан'}</h2>
          <div className="rapid-summary__stats">
            <div><strong>{good}/{results.length}</strong><span>вовремя и по теме</span></div>
            <div><strong>{inTime}/{results.length}</strong><span>начал вовремя</span></div>
            <div><strong>{avg == null ? '—' : `${seconds(avg)} с`}</strong><span>средняя реакция</span></div>
            <div><strong>+{xp}</strong><span>{plural(xp, ['очко', 'очка', 'очков'])}</span></div>
          </div>
          <p className="muted">{good < results.length ? 'Повтори раунд: реплики будут другими. Чем чаще отвечаешь сразу, тем меньше переводишь в голове.' : 'Ты отвечаешь без пауз. Попробуй уровень выше на главной.'}</p>
          <div className="rapid-summary__actions">
            <button type="button" className="button button--primary" onClick={begin} disabled={busy}>Ещё раунд</button>
            <a className="button" href="#/">На главную</a>
          </div>
        </section>
      </Screen>
    )
  }

  const item = round.items[index]
  const late = left <= 0 && !started
  const speaker = { id: item.scenario_id, name: item.character, mood: phase === 'ask' ? 'talk' : 'smile' }
  return (
    <Screen title="Быстрый ответ" actions={toggles} side={<Scene key={index} {...speaker} />}>
      <div className="rapid-progress" aria-label={`Реплика ${index + 1} из ${round.items.length}`}>
        {round.items.map((_, i) => (
          <span key={i} className={i < index ? 'rapid-progress__dot rapid-progress__dot--done' : i === index ? 'rapid-progress__dot rapid-progress__dot--now' : 'rapid-progress__dot'} />
        ))}
      </div>

      <section className="rapid-card card">
        <div className="rapid-card__art"><Scene {...speaker} wide /></div>
        <div className="rapid-card__scene">{item.title} · {item.character}</div>
        <p className="rapid-card__line" lang="en">
          {item.line}
          {ttsSupported && (
            <button type="button" className="icon-button" onClick={() => speak(item.line, 0.95)} aria-label={t('speech.listen')}>
              <SpeakerIcon size={18} />
            </button>
          )}
        </p>

        {phase === 'ask' && (
          <>
            <div className="rapid-card__timer">
              {started ? <span className="rapid-card__go">Отвечаешь за {seconds(reaction.current)} с</span>
                : late ? <span className="rapid-card__late">Время вышло. Всё равно ответь</span>
                : <Countdown left={left} total={round.seconds * 1000} />}
            </div>
            {recognition.listening && <Wave active />}
            {recognition.listening && <p className="speak__interim" lang="en">{recognition.interim || 'Говори…'}</p>}
            <div className="rapid-card__controls">
              {voice && recognition.supported && (
                <button type="button" className={recognition.listening ? 'mic mic--small mic--on' : 'mic mic--small'}
                  onClick={() => (recognition.listening ? recognition.stop() : listen(item))} disabled={busy}
                  aria-label={recognition.listening ? t('speech.micStop') : t('speech.micStart')}>
                  <span className="mic__icon"><MicIcon size={28} /></span>
                </button>
              )}
              <form className="composer__form rapid-card__form" onSubmit={(e) => { e.preventDefault(); if (text.trim()) { recognition.stop(); submit(text, item) } }}>
                <input className="input" value={text} lang="en" autoComplete="off" maxLength={300}
                  placeholder={voice && recognition.supported ? 'или напиши ответ' : 'Пиши ответ на английском'}
                  autoFocus={!voice}
                  onChange={(e) => { setText(e.target.value); markStart() }} />
                <button type="submit" className="button button--primary" disabled={busy || !text.trim()}>{t('dialog.send')}</button>
              </form>
            </div>
            {recognition.error && <p className="form-error">{t(`speech.errors.${recognition.error}`).startsWith('speech.') ? t('speech.retry') : t(`speech.errors.${recognition.error}`)}</p>}
            <button type="button" className="link-button" onClick={skip} disabled={busy}>Не знаю, покажи образец</button>
          </>
        )}

        {phase === 'feedback' && feedback && (
          <div className="rapid-feedback" role="status">
            <div className={feedback.ok && feedback.in_time ? 'rapid-feedback__verdict rapid-feedback__verdict--ok' : 'rapid-feedback__verdict'}>
              {!feedback.answer ? 'Пропущено' : feedback.care ? 'Сейчас важнее не урок' : feedback.ok && feedback.in_time ? `Вовремя и по теме · +${feedback.xp}`
                : feedback.ok ? 'По теме, но с паузой' : 'Ответ не по ситуации'}
              {feedback.reaction_ms != null && <span> · реакция {seconds(feedback.reaction_ms)} с</span>}
            </div>
            {feedback.answer && <p>Ты сказал: <span lang="en">{feedback.answer}</span></p>}
            {feedback.care && <Care />}
            {!feedback.ok && !feedback.care && <p className="muted small">Задача была: {lowerFirst(feedback.goal)}</p>}
            {feedback.errors.map((e, i) => (
              <p key={i} className="rapid-feedback__fix"><span className="strike">{e.student_text}</span> → <b>{e.corrected}</b><br /><span className="muted small">{e.explanation_native}</span></p>
            ))}
            <p className="rapid-feedback__sample">
              Можно сказать: <b lang="en">{feedback.sample}</b>
              {ttsSupported && (
                <button type="button" className="icon-button" onClick={() => speak(feedback.sample, 0.9)} aria-label={t('speech.listen')}>
                  <SpeakerIcon size={16} />
                </button>
              )}
            </p>
            <button type="button" className="button button--primary button--block" onClick={next} autoFocus>
              {index + 1 < round.items.length ? 'Следующая реплика' : 'Итоги'}
            </button>
          </div>
        )}
        {error && <p role="alert" className="form-error">{error}</p>}
      </section>
    </Screen>
  )
}
