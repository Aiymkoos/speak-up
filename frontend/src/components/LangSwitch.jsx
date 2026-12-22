import { setLang, useLang } from '../i18n/index.js'

export default function LangSwitch() {
  const lang = useLang()
  return (
    <div className="lang-switch no-print" role="group" aria-label="Язык интерфейса">
      {[['kk', 'Қаз'], ['ru', 'Рус']].map(([id, label]) => (
        <button key={id} type="button" lang={id} aria-pressed={lang === id} translate="no"
          className={lang === id ? 'lang-switch__item lang-switch__item--on' : 'lang-switch__item'} onClick={() => setLang(id)}>
          {label}
        </button>
      ))}
    </div>
  )
}
