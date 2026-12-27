import { createSlice } from '@reduxjs/toolkit'
import type { PayloadAction } from '@reduxjs/toolkit'

interface AuthState {
  token: string | null
  userId: string | null
  tenantId: string | null
  email: string | null
  role: string | null
}

const initialState: AuthState = {
  token: null,
  userId: null,
  tenantId: null,
  email: null,
  role: null,
}

const authSlice = createSlice({
  name: 'auth',
  initialState,
  reducers: {
    setCredentials: (state, action: PayloadAction<{
      token: string
      user_id: string
      tenant_id: string
      email: string
      role: string
    }>) => {
      state.token = action.payload.token
      state.userId = action.payload.user_id
      state.tenantId = action.payload.tenant_id
      state.email = action.payload.email
      state.role = action.payload.role
    },
    logout: (state) => {
      state.token = null
      state.userId = null
      state.tenantId = null
      state.email = null
      state.role = null
    },
  },
})

export const { setCredentials, logout } = authSlice.actions
export default authSlice.reducer
