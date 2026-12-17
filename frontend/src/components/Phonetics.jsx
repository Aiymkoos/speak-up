import { speak, ttsSupported } from '../speech.js'
import { loadStudent } from '../session.js'

export const recordingSupported = Boolean(
  typeof navigator !== 'undefined' && navigator.mediaDevices?.getUserMedia && window.MediaRecorder && window.OfflineAudioContext,
)

// Перевод записи в 16 кГц моно на устройстве: у телефонов разные частоты.
async function convert(blob) {
  const decoder = new OfflineAudioContext(1, 1, 16000)
  const audio = await decoder.decodeAudioData(await blob.arrayBuffer())
  const samples = audio.getChannelData(0)
  return Int16Array.from(samples, (x) => Math.round(Math.max(-1, Math.min(1, x)) * 32767))
}

// Разбор звуков и ударения на сервере. Запись не сохраняется.
export async function analyzeSounds(blob, target) {
  const body = await convert(blob)
  const res = await fetch('/api/sounds?target=' + encodeURIComponent(target), {
    method: 'POST',
    body,
    headers: { 'Content-Type': 'application/octet-stream', 'X-Student-Token': loadStudent()?.token || '' },
  })
  if (!res.ok) throw Error(res.status === 422 ? 'Не удалось различить звуки. Повтори ближе к микрофону.' : 'Разбор звуков сейчас недоступен.')
  return res.json()
}

const ORDINAL = ['1-й', '2-й', '3-й', '4-й', '5-й', '6-й']

// Слово по слогам, ударный слог крупнее: com·PU·ter.
function Syllables({ word, stress }) {
  if (!stress.parts) return <span>{word}</span>
  return <span className="syllables">{stress.parts.map((part, i) =>
    <span key={i} className={i === stress.expected ? 'syllables__stressed' : ''}>{i ? '·' : ''}{i === stress.expected ? part.toUpperCase() : part}</span>)}</span>
}

function stressNote(stress) {
  const where = (i) => stress.parts ? `«${stress.parts[i]}»` : `${ORDINAL[i] || i + 1 + '-й'} слог`
  if (stress.ok === true) return { cls: 'stress--ok', text: 'Ударение верно' }
  if (stress.ok === false) return { cls: 'stress--bad', text: `Ударение на ${where(stress.heard)}, нужно на ${where(stress.expected)}` }
  if (stress.heard != null) return { cls: '', text: 'Ударение не определилось точно' }
  return { cls: '', text: `Ударение на ${where(stress.expected)}` }
}

// Звуки по словам: совпадения с образцом и ударение.
export function SoundResult({ result }) {
  return (
    <div className="phonetics" role="status">
      <h3>Звуки по словам</h3>
      <p className="muted small">Нажми на слово, чтобы послушать его медленно. Число показывает, сколько звуков совпало с образцом, это не оценка акцента. Ударный слог написан заглавными буквами.</p>
      <div className="sound-list">{result.words.map(({ word, phones, exact, stress }, i) => {
        const note = stress && stressNote(stress)
        const good = phones.length && exact / phones.length >= 0.7
        return (
          <button key={i} type="button" disabled={!ttsSupported} onClick={() => speak(word, 0.7)}
            className={[good ? 'matched' : '', stress?.ok === false ? 'stress-miss' : ''].join(' ')}>
            <b lang="en">{stress ? <Syllables word={word} stress={stress} /> : word}</b>
            <small>{phones.length ? (good ? 'Звуки совпали' : 'Сверь с образцом') + ' · ' + exact + '/' + phones.length : 'Нет образца'}</small>
            {note && <small className={'stress ' + note.cls}>{note.text}</small>}
          </button>
        )
      })}</div>
      {result.words.some((w) => w.stress?.ok === false) && <p className="stress-tip">Послушай слово медленно и повтори, сделав ударный слог громче и длиннее.</p>}
    </div>
  )
}
