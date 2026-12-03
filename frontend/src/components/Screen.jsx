import { t } from '../strings.js'
import { go } from '../router.js'

// Общая обёртка экрана: шапка с кнопкой «Назад» и заголовком.
export default function Screen({ title, back = '/', actions, wide = false, children }) {
  return (
    <div className={wide ? 'screen screen--wide' : 'screen'}>
      <header className="topbar">
        {back !== null && (
          <button type="button" className="link-button" onClick={() => go(back)}>
            ← {t('common.back')}
          </button>
        )}
        {title && <h1 className="topbar__title">{title}</h1>}
        <div className="topbar__actions">{actions}</div>
      </header>
      <main>{children}</main>
    </div>
  )
}
