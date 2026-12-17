// Упрощённый вход для хакатона: данные сессии лежат в localStorage браузера.
const STUDENT_KEY = 'speakup.student'
const TEACHER_KEY = 'speakup.teacher'

function load(key) {
  try {
    return JSON.parse(localStorage.getItem(key)) || null
  } catch {
    return null
  }
}

function save(key, value) {
  if (value) localStorage.setItem(key, JSON.stringify(value))
  else localStorage.removeItem(key)
}

export const loadStudent = () => load(STUDENT_KEY)?.token ? load(STUDENT_KEY) : null
export const saveStudent = (value) => save(STUDENT_KEY, value)
// Старые сессии хранили PIN: такие забываем, учитель войдёт заново и получит токен.
export const loadTeacher = () => {
  const value = load(TEACHER_KEY)
  if (value && !value.token) localStorage.removeItem(TEACHER_KEY)
  return value?.token ? value : null
}
export const saveTeacher = (value) => save(TEACHER_KEY, value)
