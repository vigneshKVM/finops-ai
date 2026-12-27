import { createSlice } from '@reduxjs/toolkit'
import type { PayloadAction } from '@reduxjs/toolkit'

interface Message {
  id: string
  role: 'user' | 'assistant'
  content: string
  created_at: string
}

interface Thread {
  id: string
  title: string
  created_at: string
}

interface ChatState {
  threads: Thread[]
  currentThreadId: string | null
  messages: Message[]
  sending: boolean
}

const initialState: ChatState = {
  threads: [],
  currentThreadId: null,
  messages: [],
  sending: false,
}

const chatSlice = createSlice({
  name: 'chat',
  initialState,
  reducers: {
    setThreads: (state, action: PayloadAction<Thread[]>) => {
      state.threads = action.payload
    },
    addThread: (state, action: PayloadAction<Thread>) => {
      state.threads.unshift(action.payload)
    },
    setCurrentThread: (state, action: PayloadAction<string>) => {
      state.currentThreadId = action.payload
    },
    setMessages: (state, action: PayloadAction<Message[]>) => {
      state.messages = action.payload
    },
    addMessage: (state, action: PayloadAction<Message>) => {
      state.messages.push(action.payload)
    },
    setSending: (state, action: PayloadAction<boolean>) => {
      state.sending = action.payload
    },
  },
})

export const { setThreads, addThread, setCurrentThread, setMessages, addMessage, setSending } = chatSlice.actions
export default chatSlice.reducer
