import { t } from '../strings.js'
import { speak, ttsSupported } from '../speech.js'
import { CheckIcon, SpeakerIcon } from './icons.jsx'

// Разбор после диалога: не больше трёх главных ошибок, объяснение по-русски.
export default function DialogReview({ review, onAgain, onOther }) {
  return (
    <div className="review">
      <div className="review__stats">
        <div className="tile">
          <div className="tile__value">{review.turns}</div>
          <div className="tile__label">{t('dialog.statTurns')}</div>
        </div>
        <div className="tile">
          <div className="tile__value">{review.hints_used}</div>
          <div className="tile__label">{t('dialog.statHints')}</div>
        </div>
        <div className="tile">
          <div className="tile__value">{review.total_errors}</div>
          <div className="tile__label">{t('dialog.statErrors')}</div>
        </div>
      </div>

      {review.top_errors.length === 0 ? (
        <div className="success">
          <span className="checkmark">
            <CheckIcon />
          </span>
          <span>{t('dialog.noErrors')}</span>
        </div>
      ) : (
        <>
          <h2 className="section-title">{t('dialog.reviewIntro')}</h2>
          {review.top_errors.map((e, i) => (
            <article key={i} className="review-card" style={{ animationDelay: `${i * 120}ms` }}>
              <span className="hint__category">{t(`errors.${e.category}`)}</span>
              <div className="review-card__row review-card__row--wrong">
                <span className="review-card__label">{t('dialog.youSaid')}</span>
                <span className="review-card__text">{e.student_text}</span>
              </div>
              <div className="review-card__row review-card__row--right">
                <span className="review-card__label">{e.category === 'context' ? 'Например' : t('dialog.corrected')}</span>
                <span className="review-card__text">{e.corrected}</span>
              </div>
              {e.natural && e.natural !== e.corrected && (
                <div className="review-card__row review-card__row--native">
                  <span className="review-card__label">{t('dialog.natural')}</span>
                  <span className="review-card__text">
                    {e.natural}
                    {ttsSupported && (
                      <button type="button" className="icon-button" onClick={() => speak(e.natural)} aria-label={t('speech.listen')}>
                        <SpeakerIcon />
                      </button>
                    )}
                  </span>
                </div>
              )}
              <p className="review-card__why">{e.explanation_native}</p>
            </article>
          ))}
        </>
      )}

      <div className="review__actions">
        <button type="button" className="button" onClick={onOther}>
          {t('dialog.otherScenario')}
        </button>
        <button type="button" className="button button--primary" onClick={onAgain}>
          {t('dialog.again')}
        </button>
      </div>
    </div>
  )
}
