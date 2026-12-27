import { useState } from 'react'
import { useListMatchesQuery, useResolveMatchMutation } from '../api/finopsApi'

const STATUS_FILTERS = [
  { value: '', label: 'All' },
  { value: 'amount_mismatch', label: 'Amount Mismatch' },
  { value: 'missing_po', label: 'Missing PO' },
  { value: 'missing_payment', label: 'Missing Payment' },
  { value: 'duplicate', label: 'Duplicate' },
  { value: 'needs_review', label: 'Needs Review' },
]

const STATUS_COLORS: Record<string, string> = {
  matched: '#38a169',
  amount_mismatch: '#e53e3e',
  missing_po: '#dd6b20',
  missing_payment: '#805ad5',
  duplicate: '#d69e2e',
  needs_review: '#3182ce',
}

export default function Mismatches() {
  const [filter, setFilter] = useState('')
  const [expanded, setExpanded] = useState<string | null>(null)
  const [resolveId, setResolveId] = useState<string | null>(null)
  const [note, setNote] = useState('')

  const { data: matches = [], isLoading } = useListMatchesQuery(filter || undefined)
  const [resolveMatch, { isLoading: resolving }] = useResolveMatchMutation()

  const handleResolve = async (id: string) => {
    if (!note.trim()) return
    await resolveMatch({ id, resolution_note: note })
    setResolveId(null)
    setNote('')
  }

  return (
    <div style={styles.page}>
      <h2 style={styles.heading}>Mismatches</h2>

      <div style={styles.filters}>
        {STATUS_FILTERS.map(f => (
          <button
            key={f.value}
            style={{ ...styles.filterBtn, ...(filter === f.value ? styles.filterBtnActive : {}) }}
            onClick={() => setFilter(f.value)}
          >
            {f.label}
          </button>
        ))}
      </div>

      {isLoading ? (
        <p>Loading...</p>
      ) : (matches as any[]).length === 0 ? (
        <div style={styles.empty}>No records found.</div>
      ) : (
        <div style={styles.list}>
          {(matches as any[]).map((m: any) => (
            <div key={m.id} style={styles.card}>
              <div style={styles.cardHeader} onClick={() => setExpanded(expanded === m.id ? null : m.id)}>
                <div style={styles.cardLeft}>
                  <span style={{ ...styles.badge, background: STATUS_COLORS[m.match_status] || '#888' }}>
                    {m.match_status.replace('_', ' ')}
                  </span>
                  <span style={styles.invoiceNum}>{m.invoice_number || '—'}</span>
                  <span style={styles.vendor}>{m.vendor_name || '—'}</span>
                </div>
                <div style={styles.cardRight}>
                  {m.total_amount && (
                    <span style={styles.amount}>₹{Number(m.total_amount).toLocaleString('en-IN')}</span>
                  )}
                  {m.amount_difference && (
                    <span style={styles.diff}>Δ ₹{Number(m.amount_difference).toLocaleString('en-IN')}</span>
                  )}
                  <span style={styles.chevron}>{expanded === m.id ? '▲' : '▼'}</span>
                </div>
              </div>

              {expanded === m.id && (
                <div style={styles.cardBody}>
                  {m.ai_explanation && (
                    <div style={styles.explanation}>
                      <p style={styles.explanationLabel}>AI Explanation</p>
                      <p style={styles.explanationText}>{m.ai_explanation}</p>
                    </div>
                  )}

                  {m.resolution_note ? (
                    <div style={styles.resolved}>
                      <p style={styles.resolvedLabel}>✅ Resolved</p>
                      <p style={styles.resolvedNote}>{m.resolution_note}</p>
                    </div>
                  ) : resolveId === m.id ? (
                    <div style={styles.resolveForm}>
                      <textarea
                        style={styles.textarea}
                        placeholder="Describe what you found and what action was taken..."
                        value={note}
                        onChange={e => setNote(e.target.value)}
                        rows={3}
                      />
                      <div style={styles.resolveActions}>
                        <button style={styles.resolveBtn} onClick={() => handleResolve(m.id)} disabled={resolving}>
                          {resolving ? 'Saving...' : 'Save Resolution'}
                        </button>
                        <button style={styles.cancelBtn} onClick={() => setResolveId(null)}>Cancel</button>
                      </div>
                    </div>
                  ) : (
                    <button style={styles.resolveBtn} onClick={() => setResolveId(m.id)}>
                      Mark as Resolved
                    </button>
                  )}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

const styles: Record<string, React.CSSProperties> = {
  page: { padding: '32px 40px' },
  heading: { margin: '0 0 20px', fontSize: 24, fontWeight: 700, color: '#1a1a2e' },
  filters: { display: 'flex', gap: 8, marginBottom: 24, flexWrap: 'wrap' },
  filterBtn: {
    padding: '6px 14px', border: '1px solid #ddd', borderRadius: 20,
    background: '#fff', cursor: 'pointer', fontSize: 13, color: '#555',
  },
  filterBtnActive: { background: '#4f46e5', color: '#fff', borderColor: '#4f46e5' },
  empty: { textAlign: 'center', padding: '60px 0', color: '#888' },
  list: { display: 'flex', flexDirection: 'column', gap: 10 },
  card: { background: '#fff', borderRadius: 10, boxShadow: '0 1px 6px rgba(0,0,0,0.06)', overflow: 'hidden' },
  cardHeader: {
    display: 'flex', justifyContent: 'space-between', alignItems: 'center',
    padding: '14px 20px', cursor: 'pointer',
  },
  cardLeft: { display: 'flex', alignItems: 'center', gap: 12 },
  cardRight: { display: 'flex', alignItems: 'center', gap: 12 },
  badge: { padding: '3px 10px', borderRadius: 20, color: '#fff', fontSize: 11, fontWeight: 600, textTransform: 'capitalize' as const },
  invoiceNum: { fontWeight: 600, fontSize: 14, color: '#1a1a2e' },
  vendor: { fontSize: 13, color: '#666' },
  amount: { fontSize: 14, fontWeight: 600, color: '#1a1a2e' },
  diff: { fontSize: 13, color: '#e53e3e', fontWeight: 500 },
  chevron: { fontSize: 11, color: '#999' },
  cardBody: { padding: '0 20px 20px', borderTop: '1px solid #f4f4f4' },
  explanation: { background: '#f8f9ff', borderRadius: 8, padding: '14px 16px', margin: '16px 0 12px' },
  explanationLabel: { margin: '0 0 6px', fontSize: 12, fontWeight: 600, color: '#4f46e5' },
  explanationText: { margin: 0, fontSize: 13, color: '#444', lineHeight: 1.6 },
  resolved: { background: '#f0fff4', borderRadius: 8, padding: '12px 16px', marginTop: 12 },
  resolvedLabel: { margin: '0 0 4px', fontSize: 12, fontWeight: 600, color: '#38a169' },
  resolvedNote: { margin: 0, fontSize: 13, color: '#444' },
  resolveForm: { marginTop: 12 },
  textarea: {
    width: '100%', padding: '10px 12px', border: '1px solid #ddd', borderRadius: 8,
    fontSize: 13, resize: 'vertical' as const, boxSizing: 'border-box' as const,
  },
  resolveActions: { display: 'flex', gap: 8, marginTop: 8 },
  resolveBtn: {
    padding: '8px 16px', background: '#4f46e5', color: '#fff',
    border: 'none', borderRadius: 8, fontSize: 13, fontWeight: 600, cursor: 'pointer',
  },
  cancelBtn: {
    padding: '8px 16px', background: '#fff', color: '#555',
    border: '1px solid #ddd', borderRadius: 8, fontSize: 13, cursor: 'pointer',
  },
}
