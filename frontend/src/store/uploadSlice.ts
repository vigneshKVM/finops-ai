import { createSlice } from '@reduxjs/toolkit'
import type { PayloadAction } from '@reduxjs/toolkit'

interface UploadJob {
  id: string
  status: string
  doc_type: string
  total_docs: number | null
  processed_docs: number
  error_message: string | null
  created_at: string
  completed_at: string | null
}

interface UploadState {
  currentJobId: string | null
  jobs: UploadJob[]
  uploading: boolean
}

const initialState: UploadState = {
  currentJobId: null,
  jobs: [],
  uploading: false,
}

const uploadSlice = createSlice({
  name: 'upload',
  initialState,
  reducers: {
    setUploading: (state, action: PayloadAction<boolean>) => {
      state.uploading = action.payload
    },
    setCurrentJob: (state, action: PayloadAction<string>) => {
      state.currentJobId = action.payload
    },
    setJobs: (state, action: PayloadAction<UploadJob[]>) => {
      state.jobs = action.payload
    },
    updateJobStatus: (state, action: PayloadAction<UploadJob>) => {
      const idx = state.jobs.findIndex(j => j.id === action.payload.id)
      if (idx >= 0) {
        state.jobs[idx] = action.payload
      } else {
        state.jobs.unshift(action.payload)
      }
    },
  },
})

export const { setUploading, setCurrentJob, setJobs, updateJobStatus } = uploadSlice.actions
export default uploadSlice.reducer
