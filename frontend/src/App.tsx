import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { useAppSelector } from './store/hooks'
import Layout from './components/Layout'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import Upload from './pages/Upload'
import Mismatches from './pages/Mismatches'
import Assistant from './pages/Assistant'

function PrivateRoute({ children }: { children: React.ReactNode }) {
  const token = useAppSelector(s => s.auth.token)
  return token ? <>{children}</> : <Navigate to="/login" replace />
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/" element={<PrivateRoute><Layout /></PrivateRoute>}>
          <Route index element={<Navigate to="/dashboard" replace />} />
          <Route path="dashboard"  element={<Dashboard />} />
          <Route path="upload"     element={<Upload />} />
          <Route path="mismatches" element={<Mismatches />} />
          <Route path="assistant"  element={<Assistant />} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
