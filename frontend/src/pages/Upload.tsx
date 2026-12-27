import { useState, useRef } from 'react'
import { useCreateJobMutation, useStartJobMutation, useGetJobQuery } from '../api/finopsApi'
import { useAppDispatch, useAppSelector } from '../store/hooks'
import { setCurrentJob, setUploading } from '../store/uploadSlice'

const DOC_TYPES = [
  { value: 'invoice', label: 'Invoices' },
  { value: 'purchase_order', label: 'Purchase Orders' },
  { value: 'bank_statement', label: 'Bank Statements' },
]

export default function Upload() {
  const [docType, setDocType] = useState('invoice')
  const [files, setFiles] = useState<File[]>([])
  const [phase, setPhase] = useState<'idle' | 'uploading' | 'processing' | 'done' | 'error'>('idle')
  const [errorMsg, setErrorMsg] = useState('')
  const fileRef = useRef<HTMLInputElement>(null)

  const dispatch = useAppDispatch()
  const currentJobId = useAppSelector(s => s.upload.currentJobId)

  const [createJob] = useCreateJobMutation()
  const [startJob] = useStartJobMutation()
  const { data: jobStatus } = useGetJobQuery(currentJobId!, {
    skip: !currentJobId || phase === 'idle' || phase === 'done',
    pollingInterval: 2000,
  })

  // Reflect job status from server into local phase
  if (jobStatus && phase === 'processing') {
    if (jobStatus.status === 'done') setPhase('done')
    if (jobStatus.status === 'failed') { setPhase('error'); setErrorMsg(jobStatus.error_message || 'Processing failed') }
  }

  const handleUpload = async () => {
    if (!files.length) return
    setPhase('uploading')
    setErrorMsg('')

    try {
      // Step 1: create job and get presigned URLs
      const result: any = await createJob({
        doc_type: docType,
        file_names: files.map(f => f.name),
      }).unwrap()

      dispatch(setCurrentJob(result.job_id))

      // Step 2: upload each file directly to S3 using the presigned URL
      await Promise.all(
        files.map(async (file, i) => {
          const res = await fetch(result.upload_urls[i].upload_url, {
            method: 'PUT',
            body: file,
            headers: { 'Content-Type': file.type || 'application/octet-stream' },
          })
          if (!res.ok) {
            throw new Error(`Failed to upload ${file.name} (HTTP ${res.status})`)
          }
        })
      )

      // Step 3: notify the API that uploads are complete so it enqueues the SQS job
      await startJob({
        jobId: result.job_id,
        s3_keys: result.upload_urls.map((u: any) => u.s3_key),
      }).unwrap()

      // Step 4: wait for worker to process
      setPhase('processing')
    } catch (err: any) {
      setPhase('error')
      setErrorMsg(err?.data?.detail || err?.message || 'Upload failed')
    }
  }

  const progress = jobStatus
    ? Math.round(((jobStatus.processed_docs || 0) / (jobStatus.total_docs || 1)) * 100)
    : 0

  return (
    <div style={styles.page}>
      <h2 style={styles.heading}>Upload Documents</h2>

      <div style={styles.card}>
        <div style={styles.field}>
          <label style={styles.label}>Document Type</label>
          <div style={styles.typeButtons}>
            {DOC_TYPES.map(t => (
              <button
                key={t.value}
                style={{ ...styles.typeBtn, ...(docType === t.value ? styles.typeBtnActive : {}) }}
                onClick={() => setDocType(t.value)}
              >
                {t.label}
              </button>
            ))}
          </div>
        </div>

        <div
          style={styles.dropzone}
          onClick={() => fileRef.current?.click()}
        >
          <input
            ref={fileRef}
            type="file"
            multiple
            accept=".pdf,.jpg,.jpeg,.png"
            style={{ display: 'none' }}
            onChange={e => setFiles(Array.from(e.target.files || []))}
          />
          {files.length === 0 ? (
            <>
              <p style={styles.dropIcon}>📄</p>
              <p style={styles.dropText}>Click to select files</p>
              <p style={styles.dropHint}>PDF, JPG, PNG supported</p>
            </>
          ) : (
            <div>
              <p style={styles.dropText}>{files.length} file(s) selected</p>
              {files.map(f => (
                <p key={f.name} style={styles.fileName}>{f.name}</p>
              ))}
            </div>
          )}
        </div>

        {phase === 'idle' && (
          <button
            style={{ ...styles.btn, ...(files.length === 0 ? styles.btnDisabled : {}) }}
            onClick={handleUpload}
            disabled={files.length === 0}
          >
            Upload {files.length > 0 ? `${files.length} file(s)` : ''}
          </button>
        )}

        {phase === 'uploading' && (
          <div style={styles.status}>
            <div style={styles.spinner} />
            <p>Uploading files to storage...</p>
          </div>
        )}

        {phase === 'processing' && (
          <div style={styles.status}>
            <div style={styles.progressBar}>
              <div style={{ ...styles.progressFill, width: `${progress}%` }} />
            </div>
            <p style={styles.progressText}>
              Processing {jobStatus?.processed_docs || 0} of {jobStatus?.total_docs || '?'} documents...
            </p>
          </div>
        )}

        {phase === 'done' && (
          <div style={styles.success}>
            <p>✅ All documents processed successfully!</p>
            <button style={styles.btn} onClick={() => { setPhase('idle'); setFiles([]) }}>
              Upload More
            </button>
          </div>
        )}

        {phase === 'error' && (
          <div style={styles.errorBox}>
            <p>❌ {errorMsg}</p>
            <button style={styles.btn} onClick={() => setPhase('idle')}>Try Again</button>
          </div>
        )}
      </div>
    </div>
  )
}

const styles: Record<string, React.CSSProperties> = {
  page: { padding: '32px 40px' },
  heading: { margin: '0 0 24px', fontSize: 24, fontWeight: 700, color: '#1a1a2e' },
  card: { background: '#fff', borderRadius: 12, padding: 32, maxWidth: 600, boxShadow: '0 1px 8px rgba(0,0,0,0.06)' },
  field: { marginBottom: 24 },
  label: { display: 'block', marginBottom: 10, fontSize: 13, fontWeight: 600, color: '#444' },
  typeButtons: { display: 'flex', gap: 10 },
  typeBtn: {
    padding: '8px 18px', border: '2px solid #ddd', borderRadius: 8,
    background: '#fff', cursor: 'pointer', fontSize: 14, fontWeight: 500, color: '#555',
  },
  typeBtnActive: { borderColor: '#4f46e5', color: '#4f46e5', background: '#f0f0ff' },
  dropzone: {
    border: '2px dashed #ddd', borderRadius: 12, padding: '40px 20px',
    textAlign: 'center', cursor: 'pointer', marginBottom: 24,
    transition: 'border-color 0.2s',
  },
  dropIcon: { fontSize: 40, margin: '0 0 8px' },
  dropText: { margin: '0 0 4px', fontSize: 15, fontWeight: 500, color: '#333' },
  dropHint: { margin: 0, fontSize: 12, color: '#999' },
  fileName: { margin: '4px 0', fontSize: 13, color: '#555' },
  btn: {
    width: '100%', padding: 14, background: '#4f46e5', color: '#fff',
    border: 'none', borderRadius: 8, fontSize: 15, fontWeight: 600, cursor: 'pointer',
  },
  btnDisabled: { background: '#ccc', cursor: 'not-allowed' },
  status: { textAlign: 'center', padding: '20px 0', color: '#555' },
  spinner: {
    width: 32, height: 32, border: '3px solid #eee',
    borderTop: '3px solid #4f46e5', borderRadius: '50%',
    animation: 'spin 0.8s linear infinite', margin: '0 auto 12px',
  },
  progressBar: { height: 8, background: '#eee', borderRadius: 4, overflow: 'hidden', marginBottom: 12 },
  progressFill: { height: '100%', background: '#4f46e5', transition: 'width 0.3s' },
  progressText: { margin: 0, fontSize: 14, color: '#555' },
  success: { textAlign: 'center', padding: '20px 0', color: '#38a169' },
  errorBox: { textAlign: 'center', padding: '20px 0', color: '#e53e3e' },
}
