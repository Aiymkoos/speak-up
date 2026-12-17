import { loadStudent } from './session.js'
export class ApiError extends Error {
  constructor(code, status) {
    super(code)
    this.code = code
    this.status = status
  }
}

export async function api(path, { method = 'GET', body, headers } = {}) {
  let response
  try {
    response = await fetch(path, {
      method,
      headers: { 'Content-Type': 'application/json', 'X-Student-Token': loadStudent()?.token || '', ...headers },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new ApiError('network', 0)
  }
  const data = await response.json().catch(() => null)
  if (!response.ok) {
    const detail = data?.detail
    const code = typeof detail === 'string' ? detail : response.status === 422 ? 'validation' : response.status >= 500 && !data ? 'server_unavailable' : 'server'
    throw new ApiError(code, response.status)
  }
  return data
}

// Заголовок называется по-старому, но в нём токен сессии учителя, а не PIN.
export const teacherHeaders = (teacher) => ({ 'X-Teacher-Pin': teacher.token })
