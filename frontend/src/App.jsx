import { useState } from 'react'
import { go, useRoute } from './router.js'
import { loadStudent, loadTeacher, saveStudent, saveTeacher } from './session.js'
import Login from './pages/Login.jsx'
import Home from './pages/Home.jsx'
import Construct from './pages/Construct.jsx'
import DialogPage from './pages/DialogPage.jsx'
import Teacher from './pages/Teacher.jsx'
import ErrorBoundary from './components/ErrorBoundary.jsx'

function Page() {
  const route = useRoute()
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

  const onStudentLogin = (value) => {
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

  return (
    <Home
      student={student}
      onLevel={(level) => updateStudent({ ...student, level })}
      onLogout={() => updateStudent(null)}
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
        <div className="page" key={route}>
          <Page />
        </div>
      </ErrorBoundary>
    </>
  )
}
