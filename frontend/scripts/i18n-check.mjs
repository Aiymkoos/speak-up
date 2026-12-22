// Показывает русские тексты из кода, у которых нет казахского перевода в src/i18n/kk.js.
// Запуск: node scripts/i18n-check.mjs  — печатает недостающее и завершается с кодом 1.
import { readFileSync, readdirSync } from 'node:fs'
import { parseAst, transformWithOxc } from 'vite'
import kk from '../src/i18n/kk.js'

const root = new URL('../src/', import.meta.url)
const files = ['App.jsx', 'strings.js', 'audio.js', 'speech.js', 'format.js',
  ...readdirSync(new URL('pages/', root)).map((f) => `pages/${f}`), ...readdirSync(new URL('components/', root)).map((f) => `components/${f}`)]
const russian = /[а-яё]/i
// Русские и должны остаться русскими: пример на русском, имена, подпись переключателя; куски порядковых числительных ищутся вместе со словом «слог».
const skip = new Set(['{0}1-й', '{0} Проверь, нет ли опечатки, или скажи проще, другим словом.', 'Русский', 'Я вчера ходил в магазин', 'Рус', 'Айым Т. Данияр К. София М.', '1-й', '2-й', '3-й', '4-й', '5-й', '6-й', '-й'])
const found = new Map()
const add = (text, file) => {
  let n = 0
  const core = text.replace(/\{[a-z]+\}/g, () => `{${n++}}`).replace(/\s+/g, ' ').trim()
  if (russian.test(core) && !skip.has(core) && !/[әғқңөұүһі]/i.test(core)) found.set(core, file)
}
const slot = (text, i) => `{${i}}`

function visit(node, file) {
  if (!node || typeof node !== 'object') return
  if (Array.isArray(node)) return node.forEach((x) => visit(x, file))
  if (node.type === 'Literal' && typeof node.value === 'string') add(node.value, file)
  if (node.type === 'TemplateLiteral') {
    add(node.quasis.map((q, i) => q.value.cooked + (i < node.expressions.length ? slot('', i) : '')).join(''), file)
    node.expressions.forEach((x) => visit(x, file))
    return
  }
  if (node.type === 'BinaryExpression' && node.operator === '+') {
    const parts = []
    const walk = (x) => (x.type === 'BinaryExpression' && x.operator === '+' ? (walk(x.left), walk(x.right)) : parts.push(x))
    walk(node)
    if (parts.some((x) => x.type === 'Literal' && typeof x.value === 'string')) {
      let n = 0
      const rest = parts.filter((x) => x.type !== 'Literal')
      add(parts.map((x) => (x.type === 'Literal' ? x.value : slot('', n++))).join(''), file)
      rest.forEach((x) => visit(x, file))
      return
    }
  }
  if (node.type === 'CallExpression' && /^_?jsxs?(DEV)?$/.test(node.callee.name || '')) {
    const children = node.arguments[1]?.properties?.find((p) => (p.key?.name || p.key?.value) === 'children')?.value
    if (children?.type === 'ArrayExpression') {
      // Соседние строки и выражения jsx-runtime склеит в одну фразу; элементы разрывают её.
      let run = []
      const flush = () => {
        if (run.some((x) => x.type === 'Literal')) {
          let n = 0
          add(run.map((x) => (x.type === 'Literal' ? x.value : slot('', n++))).join(''), file)
        }
        run.filter((x) => x.type !== 'Literal').forEach((x) => visit(x, file))
        run = []
      }
      for (const x of children.elements) {
        if (x.type === 'CallExpression' && /^_?jsxs?(DEV)?$/.test(x.callee.name || '') || (x.type === 'LogicalExpression' && x.operator !== '??') || x.type === 'ConditionalExpression') { flush(); visit(x, file) } else run.push(x)
      }
      flush()
      node.arguments[1].properties.filter((p) => p.value !== children).forEach((p) => visit(p, file))
      return
    }
  }
  for (const key of Object.keys(node)) if (key !== 'type') visit(node[key], file)
}

for (const file of files) {
  if (!/\.jsx?$/.test(file)) continue
  let source
  try { source = readFileSync(new URL(file, root), 'utf8') } catch { continue }
  const { code } = await transformWithOxc(source, file, { jsx: { runtime: 'automatic' } })
  visit(parseAst(code), file)
}
const missing = [...found].filter(([text]) => !Object.hasOwn(kk, text))
const byFile = Object.groupBy(missing, ([, file]) => file)
for (const [file, rows] of Object.entries(byFile)) console.log(`# ${file}\n${rows.map(([text]) => text).join('\n')}`)
console.log(`\nВсего текстов: ${found.size}, без перевода: ${missing.length}`)
process.exitCode = missing.length ? 1 : 0
