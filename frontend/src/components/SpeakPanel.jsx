import { useState } from 'react'
import { api } from '../api.js'
import { errorText, t } from '../strings.js'
import { speak, ttsSupported, useSpeechRecognition } from '../speech.js'
import { CheckIcon, MicIcon, SpeakerIcon } from './icons.jsx'
import Confetti from './Confetti.jsx'

/**
 * Произнести фразу вслух: озвучка образца, большая кнопка микрофона,
 * проверка на сервере. Если браузер не распознаёт речь — ввод текстом.
 */
export default function SpeakPanel({ target, attemptId, onResult }) {
  const recognition = useSpeechRecognition('en-US')
  const [typing, setTyping] = useState(!recognition.supported)
  const [typed, setTyped] = useState('')
  const [result, setResult] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const check = async (alternatives) => {
    if (!alternatives?.length) return
    setBusy(true)
    setError('')
    try {
      const response = await api('/api/check-sentence', {
        method: 'POST',
        body: { target, spoken: alternatives[0], alternatives: alternatives.slice(1), attempt_id: attemptId },
      })
      setResult(response)
      onResult?.(response)
    } catch (err) {
      setError(errorText(err.code))
    } finally {
      setBusy(false)
    }
  }

  const toggleMic = async () => {
    if (recognition.listening) {
      recognition.stop()
      return
    }
    setResult(null)
    const alternatives = await recognition.start()
    await check(alternatives)
  }

  const submitTyped = async (event) => {
    event.preventDefault()
    if (typed.trim()) await check([typed.trim()])
  }

  const micError = recognition.error && (t(`speech.errors.${recognition.error}`).startsWith('speech.')
    ? t('speech.retry')
    : t(`speech.errors.${recognition.error}`))

  return (
    <section className="speak">
      <div className="speak__target">
        <span className="speak__sentence">{target}</span>
        {ttsSupported && (
          <button type="button" className="button button--small" onClick={() => speak(target)}>
            <SpeakerIcon />
            {t('speech.listen')}
          </button>
        )}
      </div>

      {recognition.supported && !typing && (
        <div className="speak__mic-area">
          <button
            type="button"
            className={recognition.listening ? 'mic mic--on' : 'mic'}
            onClick={toggleMic}
            disabled={busy}
            aria-pressed={recognition.listening}
          >
            <span className="mic__icon">
              <MicIcon />
            </span>
            <span className="mic__label">{recognition.listening ? t('speech.micStop') : t('speech.micStart')}</span>
          </button>
          {recognition.listening && recognition.interim && <p className="speak__interim">{recognition.interim}</p>}
        </div>
      )}

      {!recognition.supported && <p className="muted">{t('speech.noMic')}</p>}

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
          <button type="submit" className="button button--primary" disabled={busy || !typed.trim()}>
            {t('speech.typeSubmit')}
          </button>
        </form>
      ) : (
        <button type="button" className="link-button" onClick={() => setTyping(true)}>
          {t('speech.typeInstead')}
        </button>
      )}

      {micError && <p className="form-error">{micError}</p>}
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
            {result.feedback === 'almost' && (
              <p className="speech-result__words">
                {result.missing_words.map((word) => (
                  <span key={word} className="missing-word">{word}</span>
                ))}
              </p>
            )}
            {result.heard && (
              <p className="muted small">
                {t('speech.heard')}: «{result.heard}»
              </p>
            )}
          </div>
        </div>
      )}
    </section>
  )
}
