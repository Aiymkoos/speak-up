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

export const loadStudent = () => load(STUDENT_KEY)
export const saveStudent = (value) => save(STUDENT_KEY, value)
export const loadTeacher = () => load(TEACHER_KEY)
export const saveTeacher = (value) => save(TEACHER_KEY, value)
