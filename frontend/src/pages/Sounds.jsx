import { useState } from 'react'
import Screen from '../components/Screen.jsx'
import { ModeArt, ModeSide } from '../components/Art.jsx'
import SpeakPanel from '../components/SpeakPanel.jsx'
import { useLessonUnit } from '../components/Lesson.jsx'

// Звуки, которые чаще всего трудны говорящим по-казахски и по-русски.
const GROUPS = [
  {
    id: 'th', title: 'Звук th', tip: 'Кончик языка между зубами и выдох. Не заменяй на «с», «з», «ф» или «т».',
    phrases: ['Thank you very much.', 'I think so.', 'This is my brother.', 'The weather is nice.', 'Three thirty.'],
  },
  {
    id: 'wv', title: 'W и V', tip: 'W: губы трубочкой, без касания зубов. V: верхние зубы касаются нижней губы.',
    phrases: ['We want water.', 'Very well, thank you.', 'What a wonderful view!', 'We visit our village.'],
  },
  {
    id: 'ii', title: 'Короткий и долгий i', tip: 'В sit звук короткий и расслабленный, в seat долгий и с улыбкой.',
    phrases: ['Sit in this seat.', 'This sheep is big.', 'It is cheap.', 'Please fill it in.'],
  },
  {
    id: 'stress', title: 'Ударение в длинных словах', tip: 'Ударный слог громче и длиннее. Сравни: COMputer неверно, comPUter верно.',
    phrases: ['My computer is new.', 'This is an interesting book.', 'It is very important.', 'The hotel is near the museum.', 'I like bananas.'],
  },
  {
    id: 'ends', title: 'Окончания слов', tip: 'Договаривай последний звук: walked, likes, played. Не добавляй гласную в конце.',
    phrases: ['I walked to school.', 'She likes cats.', 'He played football.', 'We watched a film.'],
  },
]

export default function Sounds() {
  const unit = useLessonUnit()
  const groups = unit
    ? [{ id: 'lesson', title: `Слова урока: ${unit.title}`, tip: 'Слова из темы, которую сейчас проходит класс.', phrases: unit.words.map((w) => w.en) }, ...GROUPS]
    : GROUPS
  const [groupId, setGroupId] = useState(null)
  const [target, setTarget] = useState(null)
  const [own, setOwn] = useState('')
  const group = groups.find((g) => g.id === groupId) || groups[0]

  const pick = (phrase) => {
    setTarget(phrase)
    setTimeout(() => document.querySelector('.sounds__practice')?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 50)
  }

  return (
    <Screen title="Произношение" side={<ModeSide path="/sounds" name="Emma" mood="talk" />}>
      <div className="art-band art-band--pink art-band--low"><ModeArt path="/sounds" /></div>
      <p className="sounds__intro">Выбери звук, потом фразу. Послушай образец и скажи её сам: приложение покажет, какие слова прозвучали, и разберёт звуки и ударение.</p>

      <div className="sounds__groups" role="tablist" aria-label="Что тренируем">
        {groups.map((g) => (
          <button key={g.id} type="button" role="tab" aria-selected={g.id === group.id}
            className={g.id === group.id ? 'sounds__group sounds__group--on' : 'sounds__group'}
            onClick={() => { setGroupId(g.id); setTarget(null) }}>
            {g.title}
          </button>
        ))}
      </div>

      <section className="card sounds__list">
        <p className="sounds__tip">{group.tip}</p>
        <div className="example-list">
          {group.phrases.map((phrase) => (
            <button key={phrase} type="button" lang="en" className={phrase === target ? 'example example--on' : 'example'} onClick={() => pick(phrase)}>
              {phrase}
            </button>
          ))}
        </div>
        <form className="composer__form sounds__own" onSubmit={(e) => { e.preventDefault(); if (own.trim()) pick(own.trim()) }}>
          <input className="input" value={own} onChange={(e) => setOwn(e.target.value)} maxLength={120} lang="en"
            placeholder="Или напиши свою фразу на английском" aria-label="Своя фраза на английском" />
          <button type="submit" className="button" disabled={!own.trim()}>Тренировать</button>
        </form>
      </section>

      <div className="sounds__practice">
        {target ? <SpeakPanel target={target} /> : <p className="muted">Нажми на фразу выше, чтобы начать.</p>}
      </div>
    </Screen>
  )
}
