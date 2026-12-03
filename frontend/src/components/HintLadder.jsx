import { useState } from 'react'
import ChunkBuilder from './ChunkBuilder.jsx'
import { t } from '../strings.js'
import { speak, ttsSupported } from '../speech.js'
import { SpeakerIcon } from './icons.jsx'

function shuffle(items) {
  const copy = [...items]
  for (let i = copy.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1))
    ;[copy[i], copy[j]] = [copy[j], copy[i]]
  }
  return copy
}

/**
 * Показ текущей ступени подсказки.
 * 1 — начало фразы, 2 — шаблон, 3 — блоки (как в конструкторе), 4 — готовая фраза.
 */
export default function HintLadder({ hint, onUse }) {
  const [items] = useState(() => (hint.kind === 'chunks' ? shuffle(hint.chunks) : []))
  const [message, setMessage] = useState('')
  const [highlight, setHighlight] = useState([])
  const [solved, setSolved] = useState(false)

  const checkChunks = (ids) => {
    const trap = hint.traps.find((tr) => ids.includes(tr.id))
    if (trap) {
      setMessage(trap.explanation_native)
      setHighlight([trap.id])
      return
    }
    if (ids.join() === hint.answer.join()) {
      setSolved(true)
      setMessage(t('dialog.hintChunksDone'))
      onUse(hint.full)
      return
    }
    setMessage(t('dialog.hintChunksWrong'))
  }

  const titles = { start: 'hintStart', template: 'hintTemplate', chunks: 'hintChunks', full: 'hintFull' }

  return (
    <div className="hint-ladder" role="status">
      <div className="hint-ladder__head">
        <span className="hint-ladder__level">{t('dialog.hintLevel', { n: hint.hint_level })}</span>
        <div className="hint-ladder__steps" aria-hidden="true">
          {[1, 2, 3, 4].map((n) => (
            <span key={n} className={n <= hint.hint_level ? 'dot dot--on' : 'dot'} />
          ))}
        </div>
      </div>
      <p className="hint-ladder__title">{t(`dialog.${titles[hint.kind]}`)}</p>

      {(hint.kind === 'start' || hint.kind === 'template') && <p className="hint-ladder__text">{hint.text}</p>}

      {hint.kind === 'chunks' && (
        <>
          <ChunkBuilder
            items={items}
            end={hint.end}
            onCheck={checkChunks}
            highlight={highlight}
            onChange={() => {
              setMessage('')
              setHighlight([])
            }}
            locked={solved}
          />
          {message && <p className={solved ? 'hint-ladder__ok' : 'hint-ladder__msg'}>{message}</p>}
        </>
      )}

      {hint.kind === 'full' && (
        <div className="hint-ladder__full">
          <p className="hint-ladder__text">{hint.text}</p>
          <div className="hint-ladder__actions">
            {ttsSupported && (
              <button type="button" className="button button--small" onClick={() => speak(hint.text)}>
                <SpeakerIcon />
                {t('speech.listen')}
              </button>
            )}
            <button type="button" className="button button--small" onClick={() => onUse(hint.text)}>
              {t('dialog.useHint')}
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
