// Язык интерфейса. Тексты в коде написаны по-русски, перевод ищется по самому русскому тексту в kk.js.
// Вызывать tr() в разметке не нужно: это делает jsx-runtime.js. Отсюда же переводятся и ответы сервера.
import { useEffect, useState } from 'react'
import kk from './kk.js'

const KEY = 'speakup.lang'
const RUSSIAN = /[а-яё]/i

function stored() {
  try { return window.localStorage.getItem(KEY) } catch { return null }
}

let lang = stored() === 'kk' ? 'kk' : 'ru'
document.documentElement.lang = lang

export const getLang = () => lang

export function setLang(value) {
  lang = value
  document.documentElement.lang = value
  try { window.localStorage.setItem(KEY, value) } catch { /* хранилище закрыто: язык живёт до перезагрузки */ }
  window.dispatchEvent(new Event('speakup:lang'))
}

export function useLang() {
  const [value, setValue] = useState(lang)
  useEffect(() => {
    const update = () => setValue(lang)
    window.addEventListener('speakup:lang', update)
    return () => window.removeEventListener('speakup:lang', update)
  }, [])
  return value
}

// «{0} из {1}» → выражение, которое узнаёт «3 из 12» и достаёт из него числа и слова.
const escape = (text) => text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
const patterns = Object.entries(kk)
  .filter(([source]) => source.includes('{0}'))
  .sort((a, b) => b[0].replace(/\{\d\}/g, '').length - a[0].replace(/\{\d\}/g, '').length)
  .map(([source, target]) => {
    const order = []
    // «{0} из {1}» слишком короткое, чтобы ловить любые слова («одноклассница из Лондона»): только числа и даты.
    const slot = (source.match(/[а-яё]/gi) || []).length < 4 ? '([\\d.,]+)' : '([\\s\\S]+?)'
    const body = source.split(/\{(\d)\}/).map((part, i) => {
      if (i % 2 === 0) return escape(part)
      order.push(Number(part))
      return slot
    }).join('')
    return { test: new RegExp(`^${body}$`), order, target }
  })

const cache = new Map()

const capital = (text) => text.charAt(0).toUpperCase() + text.slice(1)
export const lowerFirst = (text) => text.charAt(0).toLowerCase() + text.slice(1)

// Подставленное слово тоже может быть русским: «Артикли + Времена», «завтрак, обед», целое объяснение ошибки.
function part(value) {
  if (!RUSSIAN.test(value)) return value
  const whole = lookup(value.trim())
  if (whole !== null) return whole
  return value.split(/( \+ |, )/).map((piece) => kk[piece] ?? piece).join('')
}

function lookup(text) {
  if (Object.hasOwn(kk, text)) return kk[text]
  // «Задача была: назови цену», «(новая одноклассница)»: в словаре эти тексты с большой буквы и без скобок.
  if (Object.hasOwn(kk, capital(text))) return lowerFirst(kk[capital(text)])
  if (/^\(.+\)$/.test(text)) return `(${part(text.slice(1, -1))})`
  // «Пропуск to be + Артикли» — темы одного задания.
  if (text.includes(' + ') && text.split(' + ').every((piece) => Object.hasOwn(kk, piece))) return text.split(' + ').map((piece) => kk[piece]).join(' + ')
  for (const { test, order, target } of patterns) {
    const found = test.exec(text)
    if (!found) continue
    const values = []
    order.forEach((slot, i) => { values[slot] = found[i + 1] })
    return target.replace(/\{(\d)\}/g, (_, slot) => part(values[slot]))
  }
  return null
}

// Перевод или null, если его нет.
export function translated(text) {
  if (lang === 'ru' || typeof text !== 'string' || !RUSSIAN.test(text)) return null
  if (cache.has(text)) return cache.get(text)
  const core = text.replace(/\s+/g, ' ').trim()
  const found = lookup(core)
  const result = found === null ? null : text.match(/^\s*/)[0] + found + text.match(/\s*$/)[0]
  if (cache.size > 3000) cache.clear()
  cache.set(text, result)
  if (result === null && import.meta.env.DEV) (window.__untranslated ??= new Set()).add(core)
  return result
}

export const tr = (text) => translated(text) ?? text
