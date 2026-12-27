import { useGetMatchSummaryQuery, useListJobsQuery } from '../api/finopsApi'
import { useNavigate } from 'react-router-dom'

export default function Dashboard() {
  const { data: summary = {}, isLoading: summaryLoading } = useGetMatchSummaryQuery(undefined)
  const { data: jobs = [], isLoading: jobsLoading } = useListJobsQuery(undefined)
  const navigate = useNavigate()

  const matched    = (summary as any).matched || 0
  const mismatches = ((summary as any).amount_mismatch || 0) +
                     ((summary as any).missing_po || 0) +
                     ((summary as any).missing_payment || 0) +
                     ((summary as any).duplicate || 0)
  const needsReview = (summary as any).needs_review || 0
  const total = matched + mismatches + needsReview

  return (
    <div style={styles.page}>
      <h2 style={styles.heading}>Dashboard</h2>

      {summaryLoading ? (
        <p>Loading summary...</p>
      ) : (
        <div style={styles.cards}>
          <SummaryCard label="Total Documents" value={total} color="#4f46e5" />
          <SummaryCard label="Matched" value={matched} color="#38a169" />
          <SummaryCard label="Mismatches" value={mismatches} color="#e53e3e"
            onClick={() => navigate('/mismatches')} clickable />
          <SummaryCard label="Needs Review" value={needsReview} color="#dd6b20"
            onClick={() => navigate('/mismatches?status=needs_review')} clickable />
        </div>
      )}

      <div style={styles.section}>
        <div style={styles.sectionHeader}>
          <h3 style={styles.sectionTitle}>Recent Upload Jobs</h3>
          <button style={styles.uploadBtn} onClick={() => navigate('/upload')}>
            + Upload Documents
          </button>
        </div>

        {jobsLoading ? (
          <p>Loading jobs...</p>
        ) : jobs.length === 0 ? (
          <div style={styles.empty}>
            <p>No uploads yet.</p>
            <button style={styles.uploadBtn} onClick={() => navigate('/upload')}>
              Upload your first documents
            </button>
          </div>
        ) : (
          <table style={styles.table}>
            <thead>
              <tr>
                {['Type', 'Status', 'Progress', 'Created'].map(h => (
                  <th key={h} style={styles.th}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {(jobs as any[]).slice(0, 10).map((job: any) => (
                <tr key={job.id}>
                  <td style={styles.td}>{job.doc_type}</td>
                  <td style={styles.td}>
                    <StatusBadge status={job.status} />
                  </td>
                  <td style={styles.td}>
                    {job.total_docs ? `${job.processed_docs} / ${job.total_docs}` : '—'}
                  </td>
                  <td style={styles.td}>{new Date(job.created_at).toLocaleDateString('en-IN')}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  )
}

function SummaryCard({ label, value, color, onClick, clickable }: any) {
  return (
    <div
      style={{ ...styles.card, ...(clickable ? styles.clickableCard : {}) }}
      onClick={onClick}
    >
      <p style={styles.cardLabel}>{label}</p>
      <p style={{ ...styles.cardValue, color }}>{value}</p>
    </div>
  )
}

function StatusBadge({ status }: { status: string }) {
  const colors: Record<string, string> = {
    done: '#38a169', processing: '#4f46e5', queued: '#888', failed: '#e53e3e',
  }
  return (
    <span style={{ ...styles.badge, background: colors[status] || '#888' }}>
      {status}
    </span>
  )
}

const styles: Record<string, React.CSSProperties> = {
  page: { padding: '32px 40px' },
  heading: { margin: '0 0 24px', fontSize: 24, fontWeight: 700, color: '#1a1a2e' },
  cards: { display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 16, marginBottom: 40 },
  card: {
    background: '#fff', borderRadius: 12, padding: '24px 28px',
    boxShadow: '0 1px 8px rgba(0,0,0,0.06)',
  },
  clickableCard: { cursor: 'pointer', transition: 'transform 0.1s' },
  cardLabel: { margin: '0 0 8px', fontSize: 13, color: '#666', fontWeight: 500 },
  cardValue: { margin: 0, fontSize: 36, fontWeight: 700 },
  section: { background: '#fff', borderRadius: 12, padding: 28, boxShadow: '0 1px 8px rgba(0,0,0,0.06)' },
  sectionHeader: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 20 },
  sectionTitle: { margin: 0, fontSize: 18, fontWeight: 600, color: '#1a1a2e' },
  uploadBtn: {
    padding: '8px 16px', background: '#4f46e5', color: '#fff',
    border: 'none', borderRadius: 8, fontSize: 14, fontWeight: 600, cursor: 'pointer',
  },
  empty: { textAlign: 'center', padding: '40px 0', color: '#888' },
  table: { width: '100%', borderCollapse: 'collapse' },
  th: { padding: '10px 14px', textAlign: 'left', fontSize: 12, color: '#888', fontWeight: 600, borderBottom: '1px solid #eee' },
  td: { padding: '12px 14px', fontSize: 14, borderBottom: '1px solid #f4f4f4' },
  badge: { padding: '3px 10px', borderRadius: 20, color: '#fff', fontSize: 12, fontWeight: 600 },
}
