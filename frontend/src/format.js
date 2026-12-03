import { t } from './strings.js'

// Сервер отдаёт время в UTC без часового пояса.
export function parseServerDate(value) {
  if (!value) return null
  return new Date(/[zZ]|[+-]\d\d:\d\d$/.test(value) ? value : `${value}Z`)
}

export function relativeDay(value) {
  const date = parseServerDate(value)
  if (!date) return '—'
  const minutes = (Date.now() - date.getTime()) / 60000
  if (minutes < 5) return t('time.justNow')
  const startOfToday = new Date()
  startOfToday.setHours(0, 0, 0, 0)
  const days = Math.ceil((startOfToday - date) / 86400000)
  if (days <= 0) return t('time.today')
  if (days === 1) return t('time.yesterday')
  return t('time.daysAgo', { n: days })
}

// Русское склонение: plural(5, ['фраза', 'фразы', 'фраз']) -> 'фраз'
export function plural(n, [one, few, many]) {
  const mod10 = n % 10
  const mod100 = n % 100
  if (mod10 === 1 && mod100 !== 11) return one
  if (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14)) return few
  return many
}

export const percent =(share) => `${Math.round(share * 100)}%`
