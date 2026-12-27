import { configureStore } from '@reduxjs/toolkit'
import authReducer from './authSlice'
import uploadReducer from './uploadSlice'
import matchReducer from './matchSlice'
import chatReducer from './chatSlice'
import { finopsApi } from '../api/finopsApi'

export const store = configureStore({
  reducer: {
    auth: authReducer,
    upload: uploadReducer,
    match: matchReducer,
    chat: chatReducer,
    [finopsApi.reducerPath]: finopsApi.reducer,
  },
  middleware: (getDefaultMiddleware) =>
    getDefaultMiddleware().concat(finopsApi.middleware),
})

export type RootState = ReturnType<typeof store.getState>
export type AppDispatch = typeof store.dispatch
