import { Component } from 'react'
import { t } from '../strings.js'

// Если экран упал с ошибкой, показываем понятное сообщение вместо белой страницы.
export default class ErrorBoundary extends Component {
  state = { failed: false }

  static getDerivedStateFromError() {
    return { failed: true }
  }

  componentDidCatch(error) {
    console.error(error)
  }

  render() {
    if (!this.state.failed) return this.props.children
    return (
      <div className="screen screen--center">
        <div className="card">
          <h1 className="section-title">{t('common.crashTitle')}</h1>
          <p className="muted">{t('common.crashText')}</p>
          <button
            type="button"
            className="button button--primary button--block"
            onClick={() => {
              window.location.hash = '/'
              window.location.reload()
            }}
          >
            {t('common.toHome')}
          </button>
        </div>
      </div>
    )
  }
}
