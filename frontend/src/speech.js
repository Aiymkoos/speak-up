import { useCallback, useEffect, useRef, useState } from 'react'

// Распознавание речи (Web Speech API) и озвучка (speechSynthesis) прямо в браузере.
// Распознавание работает в Chrome и Edge, нужен HTTPS или localhost и интернет.

const Recognition = typeof window !== 'undefined' ? window.SpeechRecognition || window.webkitSpeechRecognition : undefined

export const recognitionSupported = Boolean(Recognition)
export const ttsSupported = typeof window !== 'undefined' && 'speechSynthesis' in window

/**
 * start() возвращает Promise со списком вариантов распознавания (лучший первым)
 * или null, если ничего не распознано.
 */
export function useSpeechRecognition(lang = 'en-US') {
  const [listening, setListening] = useState(false)
  const [interim, setInterim] = useState('')
  const [error, setError] = useState(null)
  const recRef = useRef(null)

  const start = useCallback(
    () =>
      new Promise((resolve) => {
        if (!Recognition) {
          resolve(null)
          return
        }
        const rec = new Recognition()
        rec.lang = lang
        rec.interimResults = true
        rec.maxAlternatives = 3
        rec.continuous = false

        let alternatives = null
        let lastInterim = ''
        let guard = null
        rec.onresult = (event) => {
          const results = Array.from(event.results)
          lastInterim = results.map((r) => r[0].transcript).join(' ').trim()
          setInterim(lastInterim)
          if (results.every((r) => r.isFinal)) {
            const count = Math.max(...results.map((r) => r.length))
            alternatives = Array.from({ length: count }, (_, k) =>
              results.map((r) => r[Math.min(k, r.length - 1)].transcript).join(' ').trim(),
            )
          }
        }
        rec.onerror = (event) => {
          if (event.error !== 'aborted') setError(event.error)
        }
        const finish = () => {
          clearTimeout(guard)
          if (recRef.current !== rec) return
          recRef.current = null
          setListening(false)
          // Safari порой не помечает результат финальным: берём последнее услышанное.
          resolve(alternatives || (lastInterim ? [lastInterim] : null))
        }
        rec.onend = finish
        // Safari порой не присылает onend: не даём экрану зависнуть на «Говори…».
        rec.finishSoon = () => { clearTimeout(guard); guard = setTimeout(() => { rec.abort(); finish() }, 1500) }
        guard = setTimeout(() => { rec.abort(); finish() }, 20000)

        recRef.current = rec
        setError(null)
        setInterim('')
        setListening(true)
        try {
          rec.start()
        } catch {
          clearTimeout(guard)
          recRef.current = null
          setListening(false)
          resolve(null)
        }
      }),
    [lang],
  )

  const stop = useCallback(() => {
    const rec = recRef.current
    if (!rec) return
    rec.stop()
    rec.finishSoon()
  }, [])

  useEffect(() => () => recRef.current?.abort(), [])

  return { supported: recognitionSupported, listening, interim, error, start, stop }
}

function pickEnglishVoice() {
  const voices = window.speechSynthesis.getVoices()
  return (
    voices.find((v) => v.lang === 'en-US' && /google|microsoft|samantha/i.test(v.name)) ||
    voices.find((v) => v.lang?.toLowerCase().startsWith('en'))
  )
}

export function speak(text, rate = 0.9, onEnd) {
  if (!ttsSupported) {
    onEnd?.()
    return
  }
  window.speechSynthesis.cancel()
  const utterance = new SpeechSynthesisUtterance(text)
  if (onEnd) {
    let called = false
    const finish = () => {
      if (!called) {
        called = true
        onEnd()
      }
    }
    utterance.onend = finish
    utterance.onerror = finish
    // Некоторые браузеры не присылают onend: страхуемся по длине фразы.
    setTimeout(finish, 1500 + text.length * 90)
  }
  utterance.lang = 'en-US'
  utterance.rate = rate
  const voice = pickEnglishVoice()
  if (voice) utterance.voice = voice
  window.speechSynthesis.speak(utterance)
}
