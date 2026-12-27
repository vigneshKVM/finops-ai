import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useAppDispatch, useAppSelector } from '../store/hooks'
import { logout } from '../store/authSlice'

const NAV_ITEMS = [
  { to: '/dashboard', label: '📊 Dashboard' },
  { to: '/upload',    label: '📤 Upload' },
  { to: '/mismatches', label: '⚠️ Mismatches' },
  { to: '/assistant', label: '💬 Assistant' },
]

export default function Layout() {
  const dispatch = useAppDispatch()
  const navigate = useNavigate()
  const email = useAppSelector(s => s.auth.email)

  const handleLogout = () => {
    dispatch(logout())
    navigate('/login')
  }

  return (
    <div style={styles.shell}>
      <nav style={styles.nav}>
        <span style={styles.brand}>FinOps AI</span>
        <div style={styles.navLinks}>
          {NAV_ITEMS.map(item => (
            <NavLink
              key={item.to}
              to={item.to}
              style={({ isActive }) => ({
                ...styles.navLink,
                ...(isActive ? styles.navLinkActive : {}),
              })}
            >
              {item.label}
            </NavLink>
          ))}
        </div>
        <div style={styles.navRight}>
          <span style={styles.email}>{email}</span>
          <button style={styles.logoutBtn} onClick={handleLogout}>Logout</button>
        </div>
      </nav>
      <main style={styles.main}>
        <Outlet />
      </main>
    </div>
  )
}

const styles: Record<string, React.CSSProperties> = {
  shell: { minHeight: '100vh', background: '#f4f6f9' },
  nav: {
    height: 60, background: '#fff', borderBottom: '1px solid #eee',
    display: 'flex', alignItems: 'center', padding: '0 32px', gap: 32,
    position: 'sticky' as const, top: 0, zIndex: 100,
  },
  brand: { fontSize: 18, fontWeight: 700, color: '#4f46e5', marginRight: 8 },
  navLinks: { display: 'flex', gap: 4, flex: 1 },
  navLink: {
    padding: '6px 14px', borderRadius: 8, fontSize: 14, fontWeight: 500,
    color: '#555', textDecoration: 'none', transition: 'background 0.15s',
  },
  navLinkActive: { background: '#f0f0ff', color: '#4f46e5' },
  navRight: { display: 'flex', alignItems: 'center', gap: 12 },
  email: { fontSize: 13, color: '#888' },
  logoutBtn: {
    padding: '6px 14px', background: 'transparent', border: '1px solid #ddd',
    borderRadius: 8, fontSize: 13, color: '#555', cursor: 'pointer',
  },
}
