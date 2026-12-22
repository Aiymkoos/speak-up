import { useState } from 'react'
import { api, teacherHeaders } from './api.js'
import { useLang } from './i18n/index.js'
import { go, readRoute, useRoute } from './router.js'
import { loadStudent, loadTeacher, saveStudent, saveTeacher, tabStorage } from './session.js'
import Login from './pages/Login.jsx'
import Home from './pages/Home.jsx'
import Construct from './pages/Construct.jsx'
import DialogPage from './pages/DialogPage.jsx'
import Teacher, { TAB_KEY } from './pages/Teacher.jsx'
import Classes from './pages/Classes.jsx'
import LevelTest from './pages/LevelTest.jsx'
import Rapid from './pages/Rapid.jsx'
import Pair from './pages/Pair.jsx'
import Sounds from './pages/Sounds.jsx'
import ErrorBoundary from './components/ErrorBoundary.jsx'

// Учитель открыл сайт по обычной ссылке (#/): сразу показываем его панель, а не форму входа.
if (readRoute() === '/' && loadTeacher() && !loadStudent()) window.location.replace('#/teacher')

// Ссылка из QR-кода: #/join/КЛАСС или #/join/КЛАСС/ЛИЧНЫЙ-КОД. Код сразу убираем из адреса и истории браузера.
let invite = null
function readInvite() {
  const [, page, classCode, code] = readRoute().split('/')
  if (page !== 'join' || !classCode) return
  invite = { classCode: decodeURIComponent(classCode), code: code ? decodeURIComponent(code) : '' }
  window.history.replaceState(null, '', '#/join')
}
readInvite()

function Page({ route }) {
  const [student, setStudent] = useState(loadStudent)
  const [teacher, setTeacher] = useState(loadTeacher)

  const updateStudent = (value) => {
    saveStudent(value)
    setStudent(value)
  }
  const updateTeacher = (value) => {
    saveTeacher(value)
    setTeacher(value)
  }

  // На общем школьном компьютере вход ученика закрывает панель учителя.
  const onStudentLogin = (value) => {
    updateTeacher(null)
    updateStudent(value)
    invite = null
    go(value.new ? '/level' : '/')
  }
  const onTeacherLogin = (value) => {
    updateTeacher(value)
    go('/teacher')
  }

  if (route === '/teacher') {
    if (!teacher) return <Login initialTab="teacher" onStudent={onStudentLogin} onTeacher={onTeacherLogin} />
    const onLogout = () => {
      api('/api/account/logout', { method: 'POST', headers: teacherHeaders(teacher) }).catch(() => {})
      updateTeacher(null)
      go('/')
    }
    const { token, account } = teacher
    if (!teacher.class_code) {
      return (
        <Classes teacher={teacher} onLogout={onLogout} onToken={(fresh) => updateTeacher({ ...teacher, token: fresh })}
          onOpen={(room, tab = 'main') => {
            tabStorage.setItem(TAB_KEY, tab)
            updateTeacher({ token, account, class_code: room.class_code, class_name: room.class_name, level: room.level })
          }} />
      )
    }
    return (
      <Teacher key={teacher.class_code} teacher={teacher} onLogout={onLogout}
        onRenamed={(room) => updateTeacher({ ...teacher, ...room })}
        onClasses={account ? () => updateTeacher({ token, account }) : null} />
    )
  }

  if (route.startsWith('/join')) {
    return <Login initialTab="student" invite={invite} onStudent={onStudentLogin} onTeacher={onTeacherLogin} />
  }

  if (!student) {
    return <Login initialTab="student" onStudent={onStudentLogin} onTeacher={onTeacherLogin} />
  }

  // База пересоздана или ученик удалён: просим войти заново.
  const onSessionLost = () => {
    updateStudent(null)
    go('/')
  }

  const onLevel = (level) => updateStudent({ ...student, level, new: false })
  if (route === '/level') return <LevelTest student={student} onLevel={onLevel} />
  if (route === '/construct') return <Construct student={student} onSessionLost={onSessionLost} />
  if (route === '/dialog') return <DialogPage student={student} onSessionLost={onSessionLost} />
  if (route === '/rapid') return <Rapid student={student} onSessionLost={onSessionLost} />
  if (route === '/pair') return <Pair onSessionLost={onSessionLost} />
  if (route === '/sounds') return <Sounds />

  return (
    <Home
      student={student}
      onLevel={(level) => {
        onLevel(level)
        api('/api/progress/level', { method: 'POST', body: { level } }).catch(() => {})
      }}
      onLogout={() => { updateStudent(null); updateTeacher(null) }}
      onSessionLost={onSessionLost}
    />
  )
}

export default function App() {
  const route = useRoute()
  const lang = useLang()
  if (/^\/join\/./.test(route)) readInvite()
  return (
    <>
      {/* Декоративные фигуры на фоне */}
      <div className="backdrop" aria-hidden="true">
        <span className="shape shape--1" />
        <span className="shape shape--2" />
        <span className="shape shape--3" />
        <span className="shape shape--4" />
      </div>
      <ErrorBoundary>
        <div className="page" data-role={route === '/teacher' ? 'teacher' : 'student'} key={route + lang}>
          <Page route={route} />
        </div>
      </ErrorBoundary>
    </>
  )
}
