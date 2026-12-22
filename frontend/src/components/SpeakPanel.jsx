import { useEffect, useRef, useState } from 'react'
import { api } from '../api.js'
import { errorText, t } from '../strings.js'
import { speak, ttsSupported, useSpeechRecognition } from '../speech.js'
import { CheckIcon, MicIcon, SpeakerIcon } from './icons.jsx'
import { SoundResult, analyzeSounds, recordingSupported } from './Phonetics.jsx'
import Wave from './Wave.jsx'
import Confetti from './Confetti.jsx'

const MAX_MS = 9000

/**
 * Одна кнопка «Скажи фразу»: браузер распознаёт слова, а запись уходит
 * на разбор звуков и ударения. Без микрофона можно ввести фразу текстом.
 */
export default function SpeakPanel({ target, attemptId, onResult }) {
  const recognition = useSpeechRecognition('en-US')
  const canSpeak = recognition.supported || recordingSupported
  const [typing, setTyping] = useState(!canSpeak)
  const [typed, setTyped] = useState('')
  const [phase, setPhase] = useState('idle')
  const [result, setResult] = useState(null)
  const [sounds, setSounds] = useState(null)
  const [error, setError] = useState('')
  const session = useRef(null)

  useEffect(() => () => session.current?.cancel(), [])
  useEffect(() => { setResult(null); setSounds(null); setError('') }, [target])

  const checkWords = async (alternatives, isTyped = false) => {
    if (!alternatives?.length) return null
    const response = await api('/api/check-sentence', {
      method: 'POST',
      body: { target, spoken: alternatives[0], alternatives: alternatives.slice(1), attempt_id: attemptId, typed: isTyped },
    })
    setResult(response)
    onResult?.(response)
    return response
  }

  const start = async () => {
    setResult(null)
    setSounds(null)
    setError('')
    let stream = null
    let recorder = null
    let recorded = Promise.resolve(null)
    if (recordingSupported) {
      try {
        stream = await navigator.mediaDevices.getUserMedia({ audio: true })
        recorder = new MediaRecorder(stream)
        const chunks = []
        recorder.ondataavailable = (e) => chunks.push(e.data)
        recorded = new Promise((resolve) => {
          recorder.onstop = () => {
            stream.getTracks().forEach((track) => track.stop())
            resolve(chunks.length ? new Blob(chunks, { type: recorder.mimeType }) : null)
          }
        })
        recorder.start()
      } catch {
        stream?.getTracks().forEach((track) => track.stop())
        stream = null
        recorder = null
        if (!recognition.supported) {
          setError('Разреши доступ к микрофону или ответь текстом.')
          return
        }
      }
    }
    const heard = recognition.supported ? recognition.start() : Promise.resolve(null)
    const stop = () => {
      clearTimeout(timer)
      if (recorder?.state === 'recording') recorder.stop()
      recognition.stop()
    }
    const timer = setTimeout(stop, MAX_MS)
    session.current = {
      stream,
      stop,
      cancel() { recorder && (recorder.onstop = null); stop(); stream?.getTracks().forEach((track) => track.stop()) },
    }
    setPhase('rec')

    // Распознавание закончилось само (ученик договорил): через миг останавливаем и запись.
    // Если слова не распознались, запись идёт дальше, пока ученик не нажмёт «Готово».
    const alternatives = await heard
    if (recorder?.state !== 'recording') stop()
    else if (alternatives?.length) setTimeout(stop, 500)
    const blob = await recorded
    session.current = null
    setPhase('busy')
    const tasks = [
      checkWords(alternatives).catch((err) => setError(errorText(err.code))),
      blob ? analyzeSounds(blob, target).then(setSounds).catch((err) => { if (!alternatives?.length) setError(err.message) }) : null,
    ]
    await Promise.all(tasks)
    if (!alternatives?.length && !blob) setError('Не получилось услышать фразу. Попробуй ещё раз или ответь текстом.')
    setPhase('idle')
  }

  const toggle = () => (phase === 'rec' ? session.current?.stop() : start())

  const submitTyped = async (event) => {
    event.preventDefault()
    if (!typed.trim()) return
    setPhase('busy')
    setError('')
    setSounds(null)
    try {
      await checkWords([typed.trim()], true)
    } catch (err) {
      setError(errorText(err.code))
    } finally {
      setPhase('idle')
    }
  }

  const micError = !typing && recognition.error && recognition.error !== 'no-speech' && (t(`speech.errors.${recognition.error}`).startsWith('speech.')
    ? t('speech.retry')
    : t(`speech.errors.${recognition.error}`))

  return (
    <section className="speak">
      <div className="speak__target">
        <span className="speak__sentence" lang="en">{target}</span>
        {ttsSupported && (
          <button type="button" className="button button--small" onClick={() => speak(target)}>
            <SpeakerIcon />
            {t('speech.listen')}
          </button>
        )}
      </div>

      {!typing && (
        <div className="speak__mic-area">
          <button
            type="button"
            className={phase === 'rec' ? 'mic mic--on' : 'mic'}
            onClick={toggle}
            disabled={phase === 'busy'}
            aria-pressed={phase === 'rec'}
          >
            <span className="mic__icon"><MicIcon /></span>
            <span className="mic__label">{phase === 'rec' ? 'Готово, проверить' : phase === 'busy' ? 'Проверяю…' : 'Нажми и скажи фразу'}</span>
          </button>
          {phase === 'rec' && session.current?.stream && <Wave stream={session.current.stream} />}
          {phase === 'rec' && <p className="speak__interim" lang="en">{recognition.interim || 'Говори… Запись остановится сама, когда договоришь.'}</p>}
          {phase === 'idle' && <p className="muted small">Проверим, все ли слова прозвучали, а потом звуки и ударение по словам. Запись не сохраняется.</p>}
        </div>
      )}

      {typing ? (
        <form className="speak__typed" onSubmit={submitTyped}>
          <input
            className="input"
            value={typed}
            onChange={(e) => setTyped(e.target.value)}
            placeholder={t('speech.typePlaceholder')}
            lang="en"
            autoCapitalize="sentences"
          />
          <button type="submit" className="button button--primary" disabled={phase === 'busy' || !typed.trim()}>
            {t('speech.typeSubmit')}
          </button>
          {canSpeak && <button type="button" className="link-button" onClick={() => setTyping(false)}>Вернуться к микрофону</button>}
        </form>
      ) : (
        <button type="button" className="link-button" onClick={() => { setTyping(true); setError('') }} disabled={phase === 'rec'}>
          {t('speech.typeInstead')}
        </button>
      )}
      {!canSpeak && <p className="muted small">{t('speech.noMic')}</p>}

      {micError && <p className="form-error">{micError} Можно ответить текстом.</p>}
      {error && <p className="form-error">{error}</p>}

      {result && (
        <div className={`speech-result speech-result--${result.feedback}`} role="status">
          {result.feedback === 'great' && <Confetti key={result.heard + result.score} />}
          {result.feedback === 'great' && (
            <span className="checkmark">
              <CheckIcon />
            </span>
          )}
          <div>
            <p className="speech-result__title">{t(`speech.${result.feedback}`)}</p>
            {result.errors?.map((item) => <p key={item.explanation_native} className="speech-result__why">{item.explanation_native}</p>)}
            {result.feedback === 'almost' && !result.errors?.length && (
              <p className="speech-result__words">
                {result.missing_words.map((word) => (
                  <span key={word} className="missing-word">{word}</span>
                ))}
              </p>
            )}
            {result.heard && (
              <p className="muted small">
                {typing ? 'Ты написал' : t('speech.heard')}: «{result.heard}»
              </p>
            )}
          </div>
        </div>
      )}
      {sounds && <SoundResult result={sounds} />}
    </section>
  )
}
