import { useEffect, useState } from 'react'
import { api, teacherHeaders } from '../api.js'
import { errorText } from '../strings.js'
import { relativeDay } from '../format.js'

const PERIODS = [
  { days: 7, label: 'Неделя' },
  { days: 30, label: 'Месяц' },
  { days: 70, label: 'Четверть' },
  { days: 0, label: 'Всё время' },
]

const dash = (value, suffix = '') => (value == null ? '—' : `${value}${suffix}`)

// Отчёт по классу: выгрузка в Excel и печатная версия (в окне печати выбрать «Сохранить как PDF»).
export default function Report({ teacher }) {
  const [days, setDays] = useState(70)
  const [report, setReport] = useState(null)
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  const base = `/api/teacher/class/${encodeURIComponent(teacher.class_code)}/report`

  useEffect(() => {
    const done = () => document.body.classList.remove('printing-report')
    window.addEventListener('afterprint', done)
    return () => window.removeEventListener('afterprint', done)
  }, [])

  const show = async () => {
    setBusy('show')
    setError('')
    try {
      setReport(await api(`${base}?days=${days}`, { headers: teacherHeaders(teacher) }))
    } catch (err) {
      setError(errorText(err.code))
    } finally {
      setBusy('')
    }
  }

  const excel = async () => {
    setBusy('excel')
    setError('')
    try {
      const response = await fetch(`${base}.xlsx?days=${days}`, { headers: teacherHeaders(teacher) })
      if (!response.ok) throw new Error()
      const url = URL.createObjectURL(await response.blob())
      const link = document.createElement('a')
      link.href = url
      link.download = `Speak Up ${teacher.class_name} ${new Date().toISOString().slice(0, 10)}.xlsx`
      document.body.append(link)
      link.click()
      link.remove()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
    } catch {
      setError('Не удалось скачать файл. Проверь соединение и повтори.')
    } finally {
      setBusy('')
    }
  }

  // PDF: если отчёт ещё не открыт, сначала собираем его, потом открываем печать.
  const print = async () => {
    if (!report) {
      setBusy('pdf')
      setError('')
      try {
        setReport(await api(`${base}?days=${days}`, { headers: teacherHeaders(teacher) }))
      } catch (err) {
        setError(errorText(err.code))
        return
      } finally {
        setBusy('')
      }
      await new Promise((resolve) => setTimeout(resolve, 100))
    }
    document.body.classList.add('printing-report')
    window.print()
  }

  const t = report?.totals
  return (
    <section className="card work report">
      <div className="report__head no-print">
        <div>
          <h2>Отчёт для СОР/СОЧ</h2>
          <p>Статистика класса за выбранный период: фразы, диалоги, быстрые ответы, ошибки и домашние задания. Excel откроется в таблицах, PDF удобно распечатать или приложить к СОР/СОЧ.</p>
        </div>
        <div className="segmented" role="radiogroup" aria-label="Период отчёта">
          {PERIODS.map((p) => (
            <button key={p.days} type="button" role="radio" aria-checked={days === p.days}
              className={days === p.days ? 'segmented__item segmented__item--active' : 'segmented__item'}
              onClick={() => { setDays(p.days); setReport(null) }}>
              {p.label}
            </button>
          ))}
        </div>
      </div>
      <div className="report__actions no-print">
        <button type="button" className="button button--primary" onClick={excel} disabled={Boolean(busy)}>
          {busy === 'excel' ? 'Готовлю файл…' : 'Скачать Excel'}
        </button>
        <button type="button" className="button" onClick={show} disabled={Boolean(busy)}>
          {busy === 'show' ? 'Собираю…' : report ? 'Обновить отчёт' : 'Показать отчёт'}
        </button>
        <button type="button" className="button" onClick={print} disabled={Boolean(busy)}>{busy === 'pdf' ? 'Собираю…' : 'Сохранить в PDF'}</button>
      </div>
      {error && <p role="alert" className="form-error">{error}</p>}

      {report && (
        <div className="report-print">
          <div className="report-print__title">
            <h2>Speak Up · отчёт по классу {report.class_name}</h2>
            <p>Период: {report.period} · уровень {report.level} · сформирован {report.generated_at}</p>
          </div>
          <div className="report-print__totals">
            <span>Занимались: <b>{t.active}</b> из {t.students}</span>
            <span>Фраз верно: <b>{t.phrases_ok}</b> </span>
            <span>С первого раза: <b>{dash(t.accuracy, '%')}</b></span>
            <span>Диалогов: <b>{t.dialogs}</b></span>
            <span>Быстрых ответов: <b>{t.rapid}</b></span>
            <span>Диалогов в парах: <b>{t.pairs}</b></span>
            <span>Ошибок: <b>{t.errors}</b></span>
          </div>
          <div className="table-wrap">
            <table className="table report-print__table">
              <thead>
                <tr>
                  <th>Ученик</th><th className="num">Фразы</th><th className="num">С первого раза</th><th className="num">Диалоги</th>
                  <th className="num">Быстрые</th><th className="num">Ошибки</th><th>Частая ошибка</th><th className="num">ДЗ</th><th>Последний раз</th>
                </tr>
              </thead>
              <tbody>
                {report.students.map((s) => (
                  <tr key={s.id}>
                    <td>{s.name}</td>
                    <td className="num">{s.phrases_ok}/{s.phrases}</td>
                    <td className="num">{dash(s.accuracy, '%')}</td>
                    <td className="num">{s.dialogs + s.pairs}</td>
                    <td className="num">{s.rapid_ok}/{s.rapid}</td>
                    <td className="num">{s.errors}</td>
                    <td>{s.top_error || '—'}</td>
                    <td className="num">{s.homework_total ? `сдано ${s.homework_done} из ${s.homework_total} · ${dash(s.homework_pct, '%')}` : 'не было'}</td>
                    <td>{relativeDay(s.last_active)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {report.categories.length > 0 && (
            <>
              <h3>Типичные ошибки</h3>
              <ul className="report-print__errors">
                {report.categories.map((c) => (
                  <li key={c.category}><b>{c.label}</b> · ошибок: {c.errors} · частая у учеников: {c.students_affected} ({dash(c.share_students, '%')})</li>
                ))}
              </ul>
            </>
          )}
          {report.homework.length > 0 && (
            <>
              <h3>Домашние задания</h3>
              <ul className="report-print__errors">
                {report.homework.map((h) => (
                  <li key={h.id}><b>ДЗ: {h.title || '№' + h.id}</b> · сдали {h.submitted} из {h.assigned} · средний результат {dash(h.average_pct, '%')}</li>
                ))}
              </ul>
            </>
          )}
        </div>
      )}
    </section>
  )
}
