import { loadStudent, saveStudent } from './session.js'

export class ApiError extends Error {
  constructor(code, status) {
    super(code)
    this.code = code
    this.status = status
  }
}

// Дольше ждать нет смысла: функция на сервере живёт не больше 30 секунд.
const TIMEOUT_MS = 30000

// Сервер забыл сессию (срок вышел или базу пересоздали): тихо входим заново под тем же именем.
// Если класс с паролем, сервер откажет, и ученик увидит обычный экран входа.
let relogin = null
function renewStudent(token) {
  const saved = loadStudent()
  if (!saved) return Promise.resolve(false)
  if (saved.token !== token) return Promise.resolve(true) // другой запрос уже обновил вход
  relogin ??= request('/api/auth/student', { method: 'POST', body: { name: saved.name, class_code: saved.class_code } })
    .then((fresh) => {
      if (loadStudent()?.token !== token) return false // за это время ученик вышел
      saveStudent({ ...fresh, level: saved.level })
      return true
    })
    .finally(() => { relogin = null })
  return relogin
}

export async function api(path, options = {}) {
  const token = loadStudent()?.token
  try {
    return await request(path, options)
  } catch (err) {
    if (err.status === 401 && err.code === 'student_not_found' && token) {
      let renewed = false
      try {
        renewed = await renewStudent(token)
      } catch (failure) {
        // Нет связи или сбой сервера: это не повод выбрасывать ученика из аккаунта.
        if (failure.status === 0 || failure.status >= 500) throw failure
      }
      if (renewed) return request(path, options)
    }
    throw err
  }
}

async function request(path, { method = 'GET', body, headers } = {}) {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS)
  try {
    return await send(path, { method, body, headers, signal: controller.signal })
  } finally {
    clearTimeout(timer)
  }
}

async function send(path, { method, body, headers, signal }) {
  let response
  try {
    response = await fetch(path, {
      signal,
      method,
      headers: { 'Content-Type': 'application/json', 'X-Student-Token': loadStudent()?.token || '', ...headers },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new ApiError('network', 0)
  }
  const data = await response.json().catch(() => null)
  if (signal.aborted) throw new ApiError('network', 0)
  if (!response.ok) {
    const detail = data?.detail
    const code = typeof detail === 'string' ? detail : response.status === 422 ? 'validation' : response.status >= 500 && !data ? 'server_unavailable' : 'server'
    throw new ApiError(code, response.status)
  }
  return data
}

// Заголовок называется по-старому, но в нём токен сессии учителя, а не PIN.
export const teacherHeaders = (teacher) => ({ 'X-Teacher-Pin': teacher.token })
