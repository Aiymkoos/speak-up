// Обёртка над react/jsx-runtime: переводит текст и подписи обычных тегов при выводе.
// «Сдали {n} из {total}» приходит кусками, поэтому соседние строки и числа склеиваются и ищутся целиком.
import * as React from 'react/jsx-runtime'
import { getLang, tr, translated } from './index.js'

const ATTRIBUTES = ['placeholder', 'title', 'aria-label', 'alt']
const isText = (node) => typeof node === 'string' || typeof node === 'number'

function translateChildren(children) {
  if (typeof children === 'string') return tr(children)
  if (!Array.isArray(children) || !children.some((node) => typeof node === 'string')) return children
  const out = []
  let run = []
  const flush = () => {
    if (!run.length) return
    const whole = run.some((node) => typeof node === 'string') ? translated(run.join('')) : null
    if (whole !== null) out.push(whole)
    else out.push(...run.map(tr))
    run = []
  }
  for (const node of children) {
    if (isText(node)) run.push(node)
    else {
      flush()
      out.push(node)
    }
  }
  flush()
  return out
}

export function translateProps(type, props) {
  if (getLang() === 'ru' || !props || (typeof type === 'function') || (typeof type === 'object' && type !== null)) return props
  const next = { ...props }
  if (typeof type === 'string') for (const name of ATTRIBUTES) if (typeof next[name] === 'string') next[name] = tr(next[name])
  if ('children' in next && props.translate !== 'no') next.children = translateChildren(next.children)
  return next
}

export const Fragment = React.Fragment
export const jsx = (type, props, key) => React.jsx(type, translateProps(type, props), key)
export const jsxs = (type, props, key) => React.jsxs(type, translateProps(type, props), key)
