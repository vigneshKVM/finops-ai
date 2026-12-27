import { createSlice } from '@reduxjs/toolkit'
import type { PayloadAction } from '@reduxjs/toolkit'

interface MatchResult {
  id: string
  match_status: string
  match_type: string
  amount_difference: number | null
  ai_explanation: string | null
  invoice_number: string | null
  vendor_name: string | null
  total_amount: number | null
  po_number: string | null
  reviewed_at: string | null
  resolution_note: string | null
  created_at: string
}

interface MatchState {
  items: MatchResult[]
  statusFilter: string | null
  summary: Record<string, number>
}

const initialState: MatchState = {
  items: [],
  statusFilter: null,
  summary: {},
}

const matchSlice = createSlice({
  name: 'match',
  initialState,
  reducers: {
    setMatches: (state, action: PayloadAction<MatchResult[]>) => {
      state.items = action.payload
    },
    setStatusFilter: (state, action: PayloadAction<string | null>) => {
      state.statusFilter = action.payload
    },
    setSummary: (state, action: PayloadAction<Record<string, number>>) => {
      state.summary = action.payload
    },
    resolveMatch: (state, action: PayloadAction<{ id: string; resolution_note: string }>) => {
      const match = state.items.find(m => m.id === action.payload.id)
      if (match) {
        match.resolution_note = action.payload.resolution_note
        match.reviewed_at = new Date().toISOString()
      }
    },
  },
})

export const { setMatches, setStatusFilter, setSummary, resolveMatch } = matchSlice.actions
export default matchSlice.reducer
