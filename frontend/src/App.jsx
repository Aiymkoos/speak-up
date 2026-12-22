import { useState } from 'react'
import { go, readRoute, useRoute } from './router.js'
import { loadStudent, loadTeacher, saveStudent, saveTeacher } from './session.js'
import Login from './pages/Login.jsx'
import Home from './pages/Home.jsx'
import Construct from './pages/Construct.jsx'
import DialogPage from './pages/DialogPage.jsx'
import Teacher from './pages/Teacher.jsx'
import Rapid from './pages/Rapid.jsx'
import Pair from './pages/Pair.jsx'
import Sounds from './pages/Sounds.jsx'
import ErrorBoundary from './components/ErrorBoundary.jsx'

// Учитель открыл сайт по обычной ссылке (#/): сразу показываем его панель, а не форму входа.
if (readRoute() === '/' && loadTeacher() && !loadStudent()) window.location.replace('#/teacher')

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
    go('/')
  }
  const onTeacherLogin = (value) => {
    updateTeacher(value)
    go('/teacher')
  }

  if (route === '/teacher') {
    return teacher ? (
      <Teacher teacher={teacher} onLogout={() => { updateTeacher(null); go('/') }} />
    ) : (
      <Login initialTab="teacher" onStudent={onStudentLogin} onTeacher={onTeacherLogin} />
    )
  }

  if (!student) {
    return <Login initialTab="student" onStudent={onStudentLogin} onTeacher={onTeacherLogin} />
  }

  // База пересоздана или ученик удалён: просим войти заново.
  const onSessionLost = () => {
    updateStudent(null)
    go('/')
  }

  if (route === '/construct') return <Construct student={student} onSessionLost={onSessionLost} />
  if (route === '/dialog') return <DialogPage student={student} onSessionLost={onSessionLost} />
  if (route === '/rapid') return <Rapid student={student} onSessionLost={onSessionLost} />
  if (route === '/pair') return <Pair onSessionLost={onSessionLost} />
  if (route === '/sounds') return <Sounds />

  return (
    <Home
      student={student}
      onLevel={(level) => updateStudent({ ...student, level })}
      onLogout={() => { updateStudent(null); updateTeacher(null) }}
      onSessionLost={onSessionLost}
    />
  )
}

export default function App() {
  const route = useRoute()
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
        <div className="page" data-role={route === '/teacher' ? 'teacher' : 'student'} key={route}>
          <Page route={route} />
        </div>
      </ErrorBoundary>
    </>
  )
}
