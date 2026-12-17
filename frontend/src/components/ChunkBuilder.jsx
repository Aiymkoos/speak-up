import { useState } from 'react'
import { t } from '../strings.js'
import { speak, ttsSupported } from '../speech.js'

const capitalize = (text) => text.charAt(0).toUpperCase() + text.slice(1)

export default function ChunkBuilder({ items, end, onCheck, busy = false, highlight = [], onChange, locked = false }) {
  const [placed, setPlaced] = useState([])
  // Куда встанет следующий блок: после удаления — на освободившееся место, иначе в конец.
  const [slot, setSlot] = useState(null)
  const [audioEnabled, setAudioEnabled] = useState(ttsSupported)
  const byId = Object.fromEntries(items.map((item) => [item.id, item]))
  const pool = items.filter((item) => !placed.includes(item.id))

  const update = (next) => {
    setPlaced(next)
    onChange?.()
  }

  const addChunk = (item) => {
    if (audioEnabled) speak(item.text, 0.95)
    if (slot == null || slot >= placed.length) {
      update([...placed, item.id])
      return
    }
    update([...placed.slice(0, slot), item.id, ...placed.slice(slot)])
    setSlot(null)
  }

  const removeChunk = (id) => {
    if (locked) return
    const index = placed.indexOf(id)
    const next = placed.filter((x) => x !== id)
    update(next)
    setSlot(index < next.length ? index : null)
  }

  const reset = () => {
    update([])
    setSlot(null)
  }

  const gap = (index) => (
    <button key="slot" type="button" className="chip-slot" onClick={() => setSlot(null)}
      aria-label="Сюда встанет следующий блок. Нажми, чтобы ставить блоки в конец">
      сюда
    </button>
  )

  return (
    <div className={locked ? 'builder builder--locked' : 'builder'}>
      <div className="builder__line" aria-live="polite">
        {placed.length === 0 && <span className="builder__placeholder">{t('construct.tapToStart')}</span>}
        {placed.map((id, index) => [
          slot === index && !locked ? gap(index) : null,
          <button
            key={id}
            type="button"
            className={highlight.includes(id) ? 'chip chip--placed chip--wrong' : 'chip chip--placed'}
            onClick={() => removeChunk(id)}
            disabled={locked}
          >
            {index === 0 && slot !== 0 ? capitalize(byId[id].text) : byId[id].text}
          </button>,
        ])}
        {placed.length > 0 && <span className="builder__end">{end}</span>}
      </div>

      {!locked && (
        <>
          <div className="builder__pool">
            {pool.map((item) => (
              <button key={item.id} type="button" className="chip" onClick={() => addChunk(item)}>
                {item.text}
              </button>
            ))}
          </div>
          <p className="builder__help">
            {slot != null && slot < placed.length
              ? 'Нажми на нужный блок внизу: он встанет на место пустой рамки «сюда».'
              : placed.length > 0
                ? t('construct.tapToRemove')
                : 'Нажимай на блоки, чтобы собрать фразу.'}
          </p>
          {ttsSupported && (
            <button type="button" className="link-button builder__audio" aria-pressed={audioEnabled} onClick={() => setAudioEnabled((enabled) => !enabled)}>
              {audioEnabled ? '🔊 Озвучивание блоков включено' : '🔇 Озвучивание блоков выключено'}
            </button>
          )}
          <div className="builder__actions">
            <button type="button" className="button" onClick={reset} disabled={!placed.length || busy}>
              {t('construct.reset')}
            </button>
            <button
              type="button"
              className="button button--primary"
              onClick={() => onCheck(placed)}
              disabled={!placed.length || busy}
            >
              {busy ? t('common.loading') : t('construct.check')}
            </button>
          </div>
        </>
      )}
    </div>
  )
}
