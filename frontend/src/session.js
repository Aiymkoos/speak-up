// Упрощённый вход для хакатона: данные сессии лежат в localStorage браузера.
const STUDENT_KEY = 'speakup.student'
const TEACHER_KEY = 'speakup.teacher'

// Во встроенных браузерах (Telegram, приватный режим) хранилище бывает закрыто и бросает ошибку.
// Тогда держим данные в памяти: вход работает, пока открыта вкладка.
function safeStorage(name) {
  const memory = new Map()
  return {
    getItem(key) {
      if (memory.has(key)) return memory.get(key)
      try { return window[name].getItem(key) } catch { return null }
    },
    setItem(key, value) {
      try {
        window[name].setItem(key, value)
        memory.delete(key)
      } catch { memory.set(key, String(value)) }
    },
    removeItem(key) {
      memory.delete(key)
      try { window[name].removeItem(key) } catch { /* хранилище закрыто */ }
    },
  }
}
const local = safeStorage('localStorage')
export const tabStorage = safeStorage('sessionStorage')

function load(key) {
  try {
    return JSON.parse(local.getItem(key)) || null
  } catch {
    return null
  }
}

function save(key, value) {
  if (value) local.setItem(key, JSON.stringify(value))
  else local.removeItem(key)
}

export const loadStudent = () => load(STUDENT_KEY)?.token ? load(STUDENT_KEY) : null
export const saveStudent = (value) => save(STUDENT_KEY, value)
// Старые сессии хранили PIN: такие забываем, учитель войдёт заново и получит токен.
export const loadTeacher = () => {
  const value = load(TEACHER_KEY)
  if (value && !value.token) local.removeItem(TEACHER_KEY)
  return value?.token ? value : null
}
export const saveTeacher = (value) => save(TEACHER_KEY, value)
