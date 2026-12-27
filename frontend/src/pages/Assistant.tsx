import { useState, useRef, useEffect } from 'react'
import {
  useListThreadsQuery,
  useCreateThreadMutation,
  useGetMessagesQuery,
  useSendMessageMutation,
} from '../api/finopsApi'
import { useAppDispatch, useAppSelector } from '../store/hooks'
import { setCurrentThread } from '../store/chatSlice'

export default function Assistant() {
  const dispatch = useAppDispatch()
  const currentThreadId = useAppSelector(s => s.chat.currentThreadId)
  const [input, setInput] = useState('')
  const bottomRef = useRef<HTMLDivElement>(null)

  const { data: threads = [] } = useListThreadsQuery(undefined)
  const { data: messages = [], refetch: refetchMessages } = useGetMessagesQuery(currentThreadId!, {
    skip: !currentThreadId,
  })
  const [createThread] = useCreateThreadMutation()
  const [sendMessage, { isLoading: sending }] = useSendMessageMutation()

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const handleNewThread = async () => {
    const thread: any = await createThread({ title: 'New conversation' }).unwrap()
    dispatch(setCurrentThread(thread.id))
  }

  const handleSend = async () => {
    if (!input.trim() || !currentThreadId || sending) return
    const content = input
    setInput('')
    await sendMessage({ threadId: currentThreadId, content })
    refetchMessages()
  }

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  return (
    <div style={styles.container}>
      {/* Sidebar */}
      <div style={styles.sidebar}>
        <button style={styles.newBtn} onClick={handleNewThread}>+ New Chat</button>
        <div style={styles.threadList}>
          {(threads as any[]).map((t: any) => (
            <div
              key={t.id}
              style={{
                ...styles.threadItem,
                ...(currentThreadId === t.id ? styles.threadItemActive : {}),
              }}
              onClick={() => dispatch(setCurrentThread(t.id))}
            >
              <p style={styles.threadTitle}>{t.title}</p>
              <p style={styles.threadDate}>{new Date(t.created_at).toLocaleDateString('en-IN')}</p>
            </div>
          ))}
        </div>
      </div>

      {/* Chat area */}
      <div style={styles.chat}>
        {!currentThreadId ? (
          <div style={styles.empty}>
            <p style={styles.emptyIcon}>💬</p>
            <p style={styles.emptyTitle}>Finance Assistant</p>
            <p style={styles.emptyHint}>Ask questions about your invoices, mismatches, and payments.</p>
            <button style={styles.startBtn} onClick={handleNewThread}>Start a conversation</button>
          </div>
        ) : (
          <>
            <div style={styles.messages}>
              {(messages as any[]).length === 0 && (
                <div style={styles.suggestions}>
                  <p style={styles.suggestLabel}>Try asking:</p>
                  {[
                    'Show me all unmatched invoices',
                    'Which invoices have amount mismatches?',
                    'What is the total value of pending payments?',
                  ].map(q => (
                    <button key={q} style={styles.suggestion} onClick={() => setInput(q)}>
                      {q}
                    </button>
                  ))}
                </div>
              )}

              {(messages as any[]).map((msg: any) => (
                <div
                  key={msg.id}
                  style={{
                    ...styles.message,
                    ...(msg.role === 'user' ? styles.userMessage : styles.assistantMessage),
                  }}
                >
                  <p style={styles.messageRole}>{msg.role === 'user' ? 'You' : 'Assistant'}</p>
                  <p style={styles.messageContent}>{msg.content}</p>
                </div>
              ))}

              {sending && (
                <div style={{ ...styles.message, ...styles.assistantMessage }}>
                  <p style={styles.messageRole}>Assistant</p>
                  <p style={{ ...styles.messageContent, color: '#999' }}>Thinking...</p>
                </div>
              )}
              <div ref={bottomRef} />
            </div>

            <div style={styles.inputArea}>
              <textarea
                style={styles.input}
                placeholder="Ask about your financial records..."
                value={input}
                onChange={e => setInput(e.target.value)}
                onKeyDown={handleKeyDown}
                rows={2}
                disabled={sending}
              />
              <button
                style={{ ...styles.sendBtn, ...(sending || !input.trim() ? styles.sendBtnDisabled : {}) }}
                onClick={handleSend}
                disabled={sending || !input.trim()}
              >
                Send
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  )
}

const styles: Record<string, React.CSSProperties> = {
  container: { display: 'flex', height: 'calc(100vh - 60px)' },
  sidebar: { width: 260, background: '#fff', borderRight: '1px solid #eee', padding: 16, display: 'flex', flexDirection: 'column' },
  newBtn: {
    width: '100%', padding: '10px', background: '#4f46e5', color: '#fff',
    border: 'none', borderRadius: 8, fontSize: 14, fontWeight: 600, cursor: 'pointer', marginBottom: 16,
  },
  threadList: { flex: 1, overflowY: 'auto' as const },
  threadItem: { padding: '10px 12px', borderRadius: 8, cursor: 'pointer', marginBottom: 4 },
  threadItemActive: { background: '#f0f0ff' },
  threadTitle: { margin: '0 0 2px', fontSize: 13, fontWeight: 500, color: '#1a1a2e' },
  threadDate: { margin: 0, fontSize: 11, color: '#999' },
  chat: { flex: 1, display: 'flex', flexDirection: 'column', background: '#f8f9fb' },
  empty: { flex: 1, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', padding: 40, textAlign: 'center' },
  emptyIcon: { fontSize: 48, margin: '0 0 12px' },
  emptyTitle: { margin: '0 0 8px', fontSize: 20, fontWeight: 700, color: '#1a1a2e' },
  emptyHint: { margin: '0 0 24px', fontSize: 14, color: '#666', maxWidth: 360 },
  startBtn: {
    padding: '12px 24px', background: '#4f46e5', color: '#fff',
    border: 'none', borderRadius: 8, fontSize: 15, fontWeight: 600, cursor: 'pointer',
  },
  messages: { flex: 1, overflowY: 'auto' as const, padding: '24px 32px', display: 'flex', flexDirection: 'column', gap: 16 },
  suggestions: { textAlign: 'center', margin: '20px auto', maxWidth: 480 },
  suggestLabel: { fontSize: 13, color: '#888', marginBottom: 10 },
  suggestion: {
    display: 'block', width: '100%', padding: '10px 16px', background: '#fff',
    border: '1px solid #ddd', borderRadius: 8, fontSize: 13, cursor: 'pointer',
    color: '#4f46e5', marginBottom: 8, textAlign: 'left' as const,
  },
  message: { maxWidth: 680, padding: '12px 16px', borderRadius: 12 },
  userMessage: { background: '#4f46e5', color: '#fff', alignSelf: 'flex-end' as const },
  assistantMessage: { background: '#fff', boxShadow: '0 1px 4px rgba(0,0,0,0.06)', alignSelf: 'flex-start' as const },
  messageRole: { margin: '0 0 4px', fontSize: 11, fontWeight: 600, opacity: 0.7 },
  messageContent: { margin: 0, fontSize: 14, lineHeight: 1.6, whiteSpace: 'pre-wrap' as const },
  inputArea: { padding: '16px 32px', background: '#fff', borderTop: '1px solid #eee', display: 'flex', gap: 12, alignItems: 'flex-end' },
  input: {
    flex: 1, padding: '10px 14px', border: '1px solid #ddd', borderRadius: 8,
    fontSize: 14, resize: 'none' as const, outline: 'none',
  },
  sendBtn: {
    padding: '10px 20px', background: '#4f46e5', color: '#fff',
    border: 'none', borderRadius: 8, fontSize: 14, fontWeight: 600, cursor: 'pointer',
  },
  sendBtnDisabled: { background: '#ccc', cursor: 'not-allowed' },
}
