import { t } from '../strings.js'

const capitalize = (text) => text.charAt(0).toUpperCase() + text.slice(1)

/**
 * Карта порядка слов: родная фраза и английская, блоки раскрашены по ролям.
 * Видно, куда «переезжает» глагол и каких слов в родном языке нет вовсе (am, do).
 */
export default function WordOrderMap({ phrase, englishOrder }) {
  const nativeRoles = new Set(phrase.native_chunks.map((c) => c.role))
  const chunkById = Object.fromEntries(phrase.chunks.map((c) => [c.id, c]))
  const english = (englishOrder || phrase.chunks.map((c) => c.id)).map((id) => chunkById[id]).filter(Boolean)
  const isNew = (chunk) => (chunk.role === 'be' || chunk.role === 'aux') && !nativeRoles.has(chunk.role)

  const insights = []
  const lastNative = phrase.native_chunks[phrase.native_chunks.length - 1]
  const lastEnglish = english[english.length - 1]
  if (phrase.native_lang === 'kk' && lastNative?.role === 'action' && lastEnglish?.role !== 'action') {
    insights.push(t('construct.insightVerbEnd'))
  }
  if (english.some((c) => c.role === 'be' && isNew(c))) insights.push(t('construct.insightBe'))
  if (english.some((c) => c.role === 'aux' && isNew(c))) insights.push(t('construct.insightAux'))

  const usedRoles = [...new Set([...phrase.native_chunks, ...english].map((c) => c.role))]

  return (
    <section className="order-map">
      <h2 className="section-title">{t('construct.orderMap')}</h2>

      <div className="order-map__row">
        <div className="order-map__label">{t(`construct.nativeRow.${phrase.native_lang}`)}</div>
        <div className="order-map__chunks">
          {phrase.native_chunks.map((chunk, index) => (
            <span key={index} className={`role-chip role--${chunk.role}`} style={{ animationDelay: `${index * 80}ms` }}>
              {index === 0 ? capitalize(chunk.text) : chunk.text}
            </span>
          ))}
        </div>
      </div>

      <div className="order-map__row">
        <div className="order-map__label">{t('construct.englishRow')}</div>
        <div className="order-map__chunks">
          {english.map((chunk, index) => (
            <span
              key={chunk.id}
              className={`role-chip role--${chunk.role}${isNew(chunk) ? ' role-chip--new' : ''}`}
              style={{ animationDelay: `${(phrase.native_chunks.length + index) * 80}ms` }}
              title={isNew(chunk) ? t('construct.noCounterpart') : undefined}
            >
              {index === 0 ? capitalize(chunk.text) : chunk.text}
              {isNew(chunk) && <span className="role-chip__note">{t('construct.noCounterpart')}</span>}
            </span>
          ))}
        </div>
      </div>

      <ul className="order-map__legend">
        {usedRoles.map((role) => (
          <li key={role}>
            <span className={`legend-dot role--${role}`} />
            {t(`roles.${role}`)}
          </li>
        ))}
      </ul>

      {insights.length > 0 && (
        <ul className="order-map__insights">
          {insights.map((text) => (
            <li key={text}>{text}</li>
          ))}
        </ul>
      )}
    </section>
  )
}
