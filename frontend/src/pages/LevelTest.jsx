import { Scene } from '../components/Art.jsx'
import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { go } from '../router.js'
import { clearDraft, loadDraft, saveDraft } from '../session.js'

// Шесть вопросов от простого к сложному: по два на каждый уровень.
const QUESTIONS = [
  { ask: 'Как сказать «Я ученик»?', options: ['I student.', 'I am a student.', 'I is student.'], right: 1 },
  { ask: 'Как сказать «У меня есть кошка»?', options: ['I have a cat.', 'Me is cat.', 'I am a cat.'], right: 0 },
  { ask: 'Выбери правильный вопрос', options: ['You like pizza?', 'Does you like pizza?', 'Do you like pizza?'], right: 2 },
  { ask: 'Yesterday I … to the cinema.', options: ['go', 'went', 'will go'], right: 1 },
  { ask: 'I have … been to Astana.', options: ['never', 'yesterday', 'no'], right: 0 },
  { ask: 'If it rains, we … at home.', options: ['stayed', 'will stay', 'staying'], right: 1 },
]
const LEVELS = {
  A1: ['Легко', 'Начнём с коротких фраз о себе, школе и покупках.'],
  A2: ['Средне', 'Готов к разговорам в кафе, в поездке и в городе.'],
  B1: ['Сложно', 'Можно рассказывать о прошлом и спорить о своём мнении.'],
}

export default function LevelTest({ student, onLevel }) {
  const [draft] = useState(() => loadDraft('level', student))
  const [index, setIndex] = useState(draft?.index || 0)
  const [score, setScore] = useState(draft?.score || 0)
  useEffect(() => saveDraft('level', student, { index, score }), [index, score])
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const done = index >= QUESTIONS.length
  const level = score >= 5 ? 'B1' : score >= 3 ? 'A2' : 'A1'

  const finish = async (value) => {
    setBusy(true)
    try {
      await api('/api/progress/level', { method: 'POST', body: { level: value } })
      clearDraft('level')
      onLevel(value)
      go('/')
    } catch {
      setError('Не удалось сохранить. Проверь соединение и повтори.')
      setBusy(false)
    }
  }
  const answer = (ok) => {
    if (ok) setScore(score + 1)
    setIndex(index + 1)
  }

  const question = QUESTIONS[index]
  return (
    <main className="screen level-test">
      <section className="card">
        <div className="art-band art-band--low"><Scene id="intro" name="Emma" mood="talk" wide /></div>
        <div className="level-test__body">
        {!done ? (
          <>
            <div className="level-test__track" role="progressbar" aria-label="Вопросы" aria-valuemin={0} aria-valuemax={QUESTIONS.length} aria-valuenow={index}>
              <span style={{ width: `${(index / QUESTIONS.length) * 100}%` }} />
            </div>
            {index === 0 && <><h1>Привет, <span translate="no">{student.name}</span>!</h1><p className="muted">Шесть коротких вопросов, чтобы подобрать тебе сложность. Это не оценка, учитель ответы не увидит.</p></>}
            <h2>{question.ask}</h2>
            <div className="level-test__options">
              {question.options.map((option, i) => (
                <button key={option} type="button" lang="en" className="button" onClick={() => answer(i === question.right)}>{option}</button>
              ))}
              <button type="button" className="link-button" onClick={() => answer(false)}>Не знаю</button>
            </div>
          </>
        ) : (
          <>
            <h1>Твоя сложность: {LEVELS[level][0]}</h1>
            <p>{LEVELS[level][1]} Поменять её можно в любой момент на главной.</p>
            <button type="button" className="button button--primary button--block" disabled={busy} onClick={() => finish(level)}>Начать заниматься</button>
          </>
        )}
        {error && <p className="form-error" role="alert">{error}</p>}
        </div>
      </section>
      {!done && <button type="button" className="link-button level-test__skip" disabled={busy} onClick={() => finish(student.level)}>Пропустить</button>}
    </main>
  )
}
