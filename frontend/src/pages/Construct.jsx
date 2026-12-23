import { useEffect, useRef, useState } from 'react'
import Screen from '../components/Screen.jsx'
import { ModeArt, ModeSide } from '../components/Art.jsx'
import ChunkBuilder from '../components/ChunkBuilder.jsx'
import WordOrderMap from '../components/WordOrderMap.jsx'
import SpeakPanel from '../components/SpeakPanel.jsx'
import { CheckIcon } from '../components/icons.jsx'
import Confetti from '../components/Confetti.jsx'
import SpeakPal from '../components/SpeakPal.jsx'
import Care from '../components/Care.jsx'
import { api } from '../api.js'
import { clearDraft, loadDraft, saveDraft, tabStorage } from '../session.js'
import { errorText, t } from '../strings.js'
import { getLang } from '../i18n/index.js'

function shuffleChunks(phrase) {
  const items = [...phrase.chunks, ...phrase.distractors].map(({ id, text }) => ({ id, text }))
  const correct = phrase.chunks.map((c) => c.id).join()
  for (let attempt = 0; attempt < 20; attempt++) {
    const copy = [...items]
    for (let i = copy.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1))
      ;[copy[i], copy[j]] = [copy[j], copy[i]]
    }
    if (copy.filter((x) => x.id.startsWith('c')).map((x) => x.id).join() !== correct) return copy
  }
  return items.reverse()
}

function Stepper({ current }) {
  const steps = ['1. Напиши мысль', '2. Собери фразу', '3. Скажи вслух']
  return (
    <div className="stepper" aria-label="Этапы упражнения">
      {steps.map((label, idx) => {
        const stepNum = idx + 1
        const cls =
          stepNum < current
            ? 'stepper__item stepper__item--done'
            : stepNum === current
              ? 'stepper__item stepper__item--active'
              : 'stepper__item'
        return (
          <div key={label} className={cls} aria-current={stepNum === current ? 'step' : undefined}>
            {stepNum < current ? '✓ ' : ''}{label}
          </div>
        )
      })}
    </div>
  )
}

export default function Construct({ student, onSessionLost }) {
  // Перезагрузка или кнопка «Назад» не должны стирать начатую фразу.
  const [draft] = useState(() => (tabStorage.getItem('speakup.quickstart') ? null : loadDraft('construct', student)))
  const [text, setText] = useState(draft?.phrase.native_text || '')
  const [examples, setExamples] = useState([])
  const [suggestions, setSuggestions] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const [phrase, setPhrase] = useState(draft?.phrase || null)
  const [items, setItems] = useState(draft?.items || [])
  const [attemptId, setAttemptId] = useState(draft?.attemptId || null)
  const [hint, setHint] = useState(null)
  const [checking, setChecking] = useState(false)
  const [solved, setSolved] = useState(draft?.solved || null)
  const [earned, setEarned] = useState(draft?.earned || 0)
  const [care, setCare] = useState(false)
  const hintRef = useRef(null)

  useEffect(() => {
    if (phrase) saveDraft('construct', student, { phrase, items, attemptId, solved, earned })
    else clearDraft('construct')
  }, [phrase, items, attemptId, solved, earned])
  // Собранную фразу после ухода с экрана не возвращаем: в следующий раз ученик начнёт новую.
  const finished = useRef(false)
  finished.current = Boolean(solved)
  useEffect(() => () => { if (finished.current) clearDraft('construct') }, [])

  const start = async (value) => {
    const nativeText = (value ?? text).trim()
    if (!nativeText) return
    setText(nativeText)
    setLoading(true)
    setError('')
    setSuggestions(null)
    setCare(false)
    try {
      const data = await api('/api/construct', { method: 'POST', body: { native_text: nativeText, level: student.level } })
      if (data.found) {
        setPhrase(data.phrase)
        setItems(shuffleChunks(data.phrase))
        setAttemptId(null)
        setHint(null)
        setSolved(null)
      } else if (data.care) {
        setCare(true)
      } else {
        setSuggestions({ list: data.suggestions, related: data.related, notice: data.notice, unknown: data.unknown || [] })
      }
    } catch (err) {
      setError(errorText(err.code))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    api(`/api/construct/examples?level=${student.level}&lang=${getLang()}`)
      .then((data) => setExamples(data.examples))
      .catch(() => setExamples([]))
  }, [student.level])

  useEffect(() => {
    const quick = tabStorage.getItem('speakup.quickstart')
    if (quick) {
      tabStorage.removeItem('speakup.quickstart')
      start(quick)
    }
  }, [])

  const check = async (ids) => {
    setChecking(true)
    setError('')
    try {
      const data = await api('/api/construct/check', {
        method: 'POST',
        body: { student_id: student.student_id, attempt_id: attemptId, phrase, assembled: ids },
      })
      setAttemptId(data.attempt_id)
      if (data.ok) {
        setHint(null)
        setEarned(data.xp)
        setSolved({ ids, sentence: data.sentence })
      } else {
        setHint(data.hint)
        // Разбор ошибки бывает ниже края экрана: показываем его.
        setTimeout(() => hintRef.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' }), 50)
      }
    } catch (err) {
      if (err.code === 'student_not_found') onSessionLost()
      else {
        setError(errorText(err.code))
        if (err.code === 'phrase_unknown') restart()
      }
    } finally {
      setChecking(false)
    }
  }

  const restart = () => {
    setPhrase(null)
    setSolved(null)
    setHint(null)
    setEarned(0)
    setText('')
  }

  if (!phrase) {
    return (
      <Screen title={t('modes.construct.title')} side={<ModeSide path="/construct" />}>
        <Stepper current={1} />
        <form
          className="card"
          onSubmit={(e) => {
            e.preventDefault()
            start()
          }}
        >
          <div className="art-band art-band--sand"><ModeArt path="/construct" /></div>
          <label className="field">
            <span className="field__label field__label--big">{t('construct.prompt')}</span>
            <span className="field__help">
              Пиши одну мысль: кто, что делает, где или когда. Например: «я люблю футбол», «мы вчера ходили в кино».
            </span>
            <textarea
              className="input textarea"
              value={text}
              onChange={(e) => setText(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault()
                  start()
                }
              }}
              placeholder={t('construct.placeholder')}
              rows={3}
              maxLength={200}
            />
          </label>
          <button type="submit" className="button button--primary button--block" disabled={loading || !text.trim()}>
            {loading ? t('construct.searching') : t('construct.submit')}
          </button>
        </form>

        {error && <div className="notice notice--error">{error}</div>}

        {care && <Care />}

        {suggestions && (
          <div className="notice notice--info">
            {suggestions.unknown.length > 0 ? (
              <p>
                {suggestions.unknown.length === 1 ? 'Не знаю слово ' : 'Не знаю слова '}
                {suggestions.unknown.map((word) => <mark key={word} className="unknown-word">{word}</mark>)}
                {' '}Проверь, нет ли опечатки, или скажи проще, другим словом.
              </p>
            ) : (
              <p>{suggestions.notice ? errorText(suggestions.notice) : t('construct.notFound')}</p>
            )}
            <p className="muted small">{suggestions.related ? 'Или нажми на похожую мысль:' : 'Похожей мысли пока нет. Можно потренироваться на готовых:'}</p>
            <div className="example-list">
              {suggestions.list.map((example) => (
                <button key={example} type="button" className="example" onClick={() => start(example)}>
                  {example}
                </button>
              ))}
            </div>
          </div>
        )}

        {!suggestions && !care && examples.length > 0 && (
          <section className="examples-card">
            <h2 className="section-title section-title--small">Не знаешь, что написать? Нажми на готовую мысль:</h2>
            <div className="example-list">
              {examples.map((example) => (
                <button key={example} type="button" className="example" onClick={() => start(example)} disabled={loading}>
                  {example}
                </button>
              ))}
            </div>
          </section>
        )}
      </Screen>
    )
  }

  return (
    <Screen title={t('modes.construct.title')} side={<ModeSide path="/construct" />}>
      <Stepper current={solved ? 3 : 2} />

      <div className="thought">
        <div className="thought__head">
          <span className="thought__label">{t('construct.yourThought')}</span>
          <button type="button" className="link-button" onClick={restart}>
            ← Другая мысль
          </button>
        </div>
        <span className="thought__text">«{phrase.native_text}»</span>
      </div>

      {!solved && (
        <p className="task">
          Собирай фразу по порядку. Осторожно: среди блоков спрятаны <b>типичные ошибки-ловушки</b>!
        </p>
      )}

      <ChunkBuilder
        key={phrase.target + phrase.native_text}
        items={items}
        end={phrase.end}
        onCheck={check}
        busy={checking}
        highlight={hint?.highlight || []}
        onChange={() => setHint(null)}
        locked={Boolean(solved)}
      />

      {hint && (
        <div className="hint" role="alert" ref={hintRef}>
          {hint.category && <span className="hint__category">{t(`errors.${hint.category}`)}</span>}
          <p className="hint__text">{hint.explanation_native}</p>
        </div>
      )}
      {error && <div className="notice notice--error">{error}</div>}

      {solved && (
        <>
          <div className="success" role="status">
            <Confetti />
            <span className="checkmark">
              <CheckIcon />
            </span>
            <span>{t('construct.solved')}</span>
          </div>
          <div className="achievement"><SpeakPal /><div><strong>Отличная работа!</strong><p>{earned ? `+${earned} очков в твою коллекцию` : 'Очки за эту фразу сегодня уже есть. Новая фраза принесёт ещё 10.'}</p></div></div>

          <WordOrderMap phrase={phrase} englishOrder={solved.ids} />

          <h2 className="section-title">{t('construct.nowSay')}</h2>
          <SpeakPanel target={solved.sentence} attemptId={attemptId} />

          <button type="button" className="button button--primary button--block new-phrase" onClick={restart}>
            {t('construct.newPhrase')}
          </button>
        </>
      )}
    </Screen>
  )
}
