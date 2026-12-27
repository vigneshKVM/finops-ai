import { createApi, fetchBaseQuery } from '@reduxjs/toolkit/query/react'
import type { RootState } from '../store/store'

export const finopsApi = createApi({
  reducerPath: 'finopsApi',
  baseQuery: fetchBaseQuery({
    baseUrl: 'http://localhost:8000',
    prepareHeaders: (headers, { getState }) => {
      const token = (getState() as RootState).auth.token
      if (token) {
        headers.set('Authorization', `Bearer ${token}`)
      }
      return headers
    },
  }),
  tagTypes: ['Job', 'Match', 'Thread', 'Message'],
  endpoints: (builder) => ({
    // --- Auth ---
    register: builder.mutation({
      query: (body) => ({ url: '/auth/register', method: 'POST', body }),
    }),
    login: builder.mutation({
      query: (body) => ({ url: '/auth/login', method: 'POST', body }),
    }),

    // --- Jobs ---
    createJob: builder.mutation({
      query: (body) => ({ url: '/jobs', method: 'POST', body }),
      invalidatesTags: ['Job'],
    }),
    startJob: builder.mutation({
      query: ({ jobId, s3_keys }: { jobId: string; s3_keys: string[] }) => ({
        url: `/jobs/${jobId}/start`,
        method: 'POST',
        body: { s3_keys },
      }),
      invalidatesTags: (_result, _error, { jobId }) => [{ type: 'Job', id: jobId }],
    }),
    listJobs: builder.query({
      query: () => '/jobs',
      providesTags: ['Job'],
    }),
    getJob: builder.query({
      query: (id: string) => `/jobs/${id}`,
      providesTags: (_result, _error, id) => [{ type: 'Job', id }],
    }),

    // --- Matches ---
    getMatchSummary: builder.query({
      query: () => '/matches/summary',
      providesTags: ['Match'],
    }),
    listMatches: builder.query({
      query: (status?: string) => status ? `/matches?status=${status}` : '/matches',
      providesTags: ['Match'],
    }),
    resolveMatch: builder.mutation({
      query: ({ id, resolution_note }: { id: string; resolution_note: string }) => ({
        url: `/matches/${id}/resolve`,
        method: 'PATCH',
        body: { resolution_note },
      }),
      invalidatesTags: ['Match'],
    }),

    // --- Chat ---
    listThreads: builder.query({
      query: () => '/chat/threads',
      providesTags: ['Thread'],
    }),
    createThread: builder.mutation({
      query: (body) => ({ url: '/chat/threads', method: 'POST', body }),
      invalidatesTags: ['Thread'],
    }),
    getMessages: builder.query({
      query: (threadId: string) => `/chat/threads/${threadId}/messages`,
      providesTags: (_result, _error, threadId) => [{ type: 'Message', id: threadId }],
    }),
    sendMessage: builder.mutation({
      query: ({ threadId, content }: { threadId: string; content: string }) => ({
        url: `/chat/threads/${threadId}/messages`,
        method: 'POST',
        body: { content },
      }),
      invalidatesTags: (_result, _error, { threadId }) => [{ type: 'Message', id: threadId }],
    }),
  }),
})

export const {
  useRegisterMutation,
  useLoginMutation,
  useCreateJobMutation,
  useStartJobMutation,
  useListJobsQuery,
  useGetJobQuery,
  useGetMatchSummaryQuery,
  useListMatchesQuery,
  useResolveMatchMutation,
  useListThreadsQuery,
  useCreateThreadMutation,
  useGetMessagesQuery,
  useSendMessageMutation,
} = finopsApi
