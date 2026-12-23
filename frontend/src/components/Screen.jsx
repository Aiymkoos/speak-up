import { t } from '../strings.js'
import { go } from '../router.js'

// Общая обёртка экрана: шапка с кнопкой «Назад» и заголовком.
// side: рисунок слева от содержимого, виден только на широком экране.
export default function Screen({ title, back = '/', actions, wide = false, side = null, children }) {
  return (
    <div className={side ? 'screen screen--split' : wide ? 'screen screen--wide' : 'screen'}>
      <header className="topbar">
        {back !== null && (
          <button type="button" className="link-button" onClick={() => go(back)}>
            ← {t('common.back')}
          </button>
        )}
        {title && <h1 className="topbar__title">{title}</h1>}
        <div className="topbar__actions">{actions}</div>
      </header>
      {side && <aside className="side" aria-hidden="true">{side}</aside>}
      <main>{children}</main>
    </div>
  )
}
