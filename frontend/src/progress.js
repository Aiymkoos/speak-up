// Награды отражают действия на этом устройстве и не заменяют статистику учителя.
const keyFor = (student) => `speakup.progress.v1.${student.class_code}.${student.student_id}.${encodeURIComponent(student.name)}`

export function loadProgress(student) {
  try {
    const data = JSON.parse(localStorage.getItem(keyFor(student)))
    if (data && Array.isArray(data.phrases) && Array.isArray(data.dialogs)) return data
  } catch {
    // В приватном режиме хранилище может быть недоступно.
  }
  return { phrases: [], dialogs: [] }
}

export function recordProgress(student, kind, id) {
  if (!['phrases', 'dialogs'].includes(kind) || id == null) return false
  try {
    const progress = loadProgress(student)
    const activity = String(id)
    if (progress[kind].includes(activity)) return false
    progress[kind].push(activity)
    localStorage.setItem(keyFor(student), JSON.stringify(progress))
    return true
  } catch {
    return false
  }
}

export function pointsFor(progress) {
  return progress.phrases.length * 10 + progress.dialogs.length * 20
}
