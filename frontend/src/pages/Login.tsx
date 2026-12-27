import { useState } from 'react'
import { useNavigate, Link } from 'react-router-dom'
import { useLoginMutation, useRegisterMutation } from '../api/finopsApi'
import { setCredentials } from '../store/authSlice'
import { useAppDispatch } from '../store/hooks'

export default function Login() {
  const [isRegister, setIsRegister] = useState(false)
  const [form, setForm] = useState({ business_name: '', email: '', password: '' })
  const [error, setError] = useState('')
  const dispatch = useAppDispatch()
  const navigate = useNavigate()

  const [login, { isLoading: loginLoading }] = useLoginMutation()
  const [register, { isLoading: registerLoading }] = useRegisterMutation()
  const isLoading = loginLoading || registerLoading

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    try {
      const result = isRegister
        ? await register({ business_name: form.business_name, email: form.email, password: form.password }).unwrap()
        : await login({ email: form.email, password: form.password }).unwrap()

      dispatch(setCredentials({
        token: result.token,
        user_id: result.user_id,
        tenant_id: result.tenant_id,
        email: result.email,
        role: result.role,
      }))
      navigate('/dashboard')
    } catch (err: any) {
      setError(err?.data?.detail || 'Something went wrong')
    }
  }

  return (
    <div style={styles.container}>
      <div style={styles.card}>
        <h1 style={styles.title}>FinOps AI</h1>
        <p style={styles.subtitle}>AI-powered finance reconciliation</p>

        <div style={styles.tabs}>
          <button
            style={{ ...styles.tab, ...(isRegister ? {} : styles.activeTab) }}
            onClick={() => setIsRegister(false)}
          >Login</button>
          <button
            style={{ ...styles.tab, ...(isRegister ? styles.activeTab : {}) }}
            onClick={() => setIsRegister(true)}
          >Register</button>
        </div>

        <form onSubmit={handleSubmit} style={styles.form}>
          {isRegister && (
            <div style={styles.field}>
              <label style={styles.label}>Business Name</label>
              <input
                style={styles.input}
                type="text"
                placeholder="Sharma Traders Pvt Ltd"
                value={form.business_name}
                onChange={e => setForm({ ...form, business_name: e.target.value })}
                required
              />
            </div>
          )}
          <div style={styles.field}>
            <label style={styles.label}>Email</label>
            <input
              style={styles.input}
              type="email"
              placeholder="admin@yourcompany.com"
              value={form.email}
              onChange={e => setForm({ ...form, email: e.target.value })}
              required
            />
          </div>
          <div style={styles.field}>
            <label style={styles.label}>Password</label>
            <input
              style={styles.input}
              type="password"
              placeholder="••••••••"
              value={form.password}
              onChange={e => setForm({ ...form, password: e.target.value })}
              required
            />
          </div>

          {error && <p style={styles.error}>{error}</p>}

          <button style={styles.button} type="submit" disabled={isLoading}>
            {isLoading ? 'Please wait...' : isRegister ? 'Create Account' : 'Login'}
          </button>
        </form>
      </div>
    </div>
  )
}

const styles: Record<string, React.CSSProperties> = {
  container: {
    minHeight: '100vh',
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    background: '#f4f6f9',
  },
  card: {
    background: '#fff',
    borderRadius: 12,
    padding: '40px 48px',
    width: 400,
    boxShadow: '0 2px 16px rgba(0,0,0,0.08)',
  },
  title: { margin: 0, fontSize: 28, fontWeight: 700, color: '#1a1a2e' },
  subtitle: { marginTop: 4, marginBottom: 24, color: '#666', fontSize: 14 },
  tabs: { display: 'flex', marginBottom: 24, borderBottom: '2px solid #eee' },
  tab: {
    flex: 1, padding: '10px 0', border: 'none', background: 'none',
    cursor: 'pointer', fontSize: 15, color: '#888', fontWeight: 500,
  },
  activeTab: { color: '#4f46e5', borderBottom: '2px solid #4f46e5', marginBottom: -2 },
  form: { display: 'flex', flexDirection: 'column', gap: 16 },
  field: { display: 'flex', flexDirection: 'column', gap: 6 },
  label: { fontSize: 13, fontWeight: 600, color: '#444' },
  input: {
    padding: '10px 14px', border: '1px solid #ddd', borderRadius: 8,
    fontSize: 14, outline: 'none',
  },
  button: {
    marginTop: 8, padding: '12px', background: '#4f46e5', color: '#fff',
    border: 'none', borderRadius: 8, fontSize: 15, fontWeight: 600,
    cursor: 'pointer',
  },
  error: { color: '#e53e3e', fontSize: 13, margin: 0 },
}
