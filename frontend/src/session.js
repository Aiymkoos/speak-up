// Сессия лежит в localStorage браузера: токен, имя и класс. Паролей и кодов здесь нет.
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

// Начатая работа (фраза, диалог, тест) переживает перезагрузку страницы. Живёт в этой вкладке и только для этого ученика.
const draftKey = (page) => `speakup.draft.${page}`
const ownerOf = (student) => `${student.class_code}.${student.student_id}`
export function loadDraft(page, student) {
  try {
    const draft = JSON.parse(tabStorage.getItem(draftKey(page)))
    return draft?.owner === ownerOf(student) ? draft.data : null
  } catch {
    return null
  }
}
export const saveDraft = (page, student, data) => tabStorage.setItem(draftKey(page), JSON.stringify({ owner: ownerOf(student), data }))
export const clearDraft = (page) => tabStorage.removeItem(draftKey(page))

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
