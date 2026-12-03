import { useMemo } from 'react'

const COLORS = ['#5b4bff', '#ff6b4a', '#ffc23d', '#22c483', '#2ea8ff', '#ff5fa2']

// Короткий салют из конфетти на успех. Без библиотек: CSS-анимация.
export default function Confetti({ count = 28 }) {
  const pieces = useMemo(
    () =>
      Array.from({ length: count }, (_, i) => {
        const angle = (Math.PI * 2 * i) / count + Math.random() * 0.4
        const dist = 70 + Math.random() * 90
        return {
          dx: `${Math.cos(angle) * dist}px`,
          dy: `${Math.sin(angle) * dist - 40}px`,
          r: `${Math.random() * 540 - 270}deg`,
          c: COLORS[i % COLORS.length],
          d: `${Math.random() * 120}ms`,
          round: i % 3 === 0,
        }
      }),
    [count],
  )
  return (
    <span className="confetti" aria-hidden="true">
      {pieces.map((p, i) => (
        <span
          key={i}
          className={p.round ? 'confetti__piece confetti__piece--round' : 'confetti__piece'}
          style={{ '--dx': p.dx, '--dy': p.dy, '--r': p.r, '--c': p.c, animationDelay: p.d }}
        />
      ))}
    </span>
  )
}
