import { useState } from 'react'
import { t } from '../strings.js'

const capitalize = (text) => text.charAt(0).toUpperCase() + text.slice(1)

/**
 * Сборка фразы нажатиями: тап по блоку внизу добавляет его во фразу, тап во фразе — убирает.
 * Без drag and drop, чтобы удобно было с телефона.
 *
 * items     — блоки в перемешанном виде [{id, text}]
 * onCheck   — вызывается с массивом id в собранном порядке
 * highlight — id блоков, которые надо подсветить как ошибочные
 * onChange  — сообщает, что ученик что-то поменял (чтобы скрыть старую подсказку)
 */
export default function ChunkBuilder({ items, end, onCheck, busy = false, highlight = [], onChange, locked = false }) {
  const [placed, setPlaced] = useState([])
  const byId = Object.fromEntries(items.map((item) => [item.id, item]))
  const pool = items.filter((item) => !placed.includes(item.id))

  const update = (next) => {
    setPlaced(next)
    onChange?.()
  }

  return (
    <div className={locked ? 'builder builder--locked' : 'builder'}>
      <div className="builder__line" aria-live="polite">
        {placed.length === 0 && <span className="builder__placeholder">{t('construct.tapToStart')}</span>}
        {placed.map((id, index) => (
          <button
            key={id}
            type="button"
            className={highlight.includes(id) ? 'chip chip--placed chip--wrong' : 'chip chip--placed'}
            onClick={() => !locked && update(placed.filter((x) => x !== id))}
            disabled={locked}
          >
            {index === 0 ? capitalize(byId[id].text) : byId[id].text}
          </button>
        ))}
        {placed.length > 0 && <span className="builder__end">{end}</span>}
      </div>

      {!locked && (
        <>
          <div className="builder__pool">
            {pool.map((item) => (
              <button key={item.id} type="button" className="chip" onClick={() => update([...placed, item.id])}>
                {item.text}
              </button>
            ))}
          </div>
          {placed.length > 0 && <p className="builder__help">{t('construct.tapToRemove')}</p>}
          <div className="builder__actions">
            <button type="button" className="button" onClick={() => update([])} disabled={!placed.length || busy}>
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
