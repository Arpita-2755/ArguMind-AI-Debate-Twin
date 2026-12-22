import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from './client'
import type {
  CreateDebateRequest,
  DebateDetail,
  DebateList,
  MemoriesOut,
  ProfileOut,
} from './types'
import { isRunning } from './types'

export const keys = {
  debates: ['debates'] as const,
  debate: (id: string) => ['debate', id] as const,
  profile: ['profile'] as const,
  memories: ['memories'] as const,
}

export function useDebates() {
  return useQuery({
    queryKey: keys.debates,
    queryFn: () => api<DebateList>('/api/v1/debates?limit=50'),
  })
}

export function useDebate(id: string) {
  return useQuery({
    queryKey: keys.debate(id),
    queryFn: () => api<DebateDetail>(`/api/v1/debates/${encodeURIComponent(id)}`),
    // The SSE stream refreshes this while a job runs; polling is only
    // the fallback if the stream drops.
    refetchInterval: (query) => {
      const data = query.state.data
      return data && isRunning(data.status) ? 5000 : false
    },
  })
}

export function useCreateDebate() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (body: CreateDebateRequest) =>
      api<DebateDetail>('/api/v1/debates', { json: body }),
    onSuccess: (debate) => {
      queryClient.setQueryData(keys.debate(debate.id), debate)
      void queryClient.invalidateQueries({ queryKey: keys.debates })
    },
  })
}

export function useSubmitTurn(id: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (argument: string) =>
      api<DebateDetail>(`/api/v1/debates/${encodeURIComponent(id)}/turns`, {
        json: { argument },
      }),
    onSuccess: (debate) => queryClient.setQueryData(keys.debate(id), debate),
  })
}

export function useFinishDebate(id: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: () =>
      api<DebateDetail>(`/api/v1/debates/${encodeURIComponent(id)}/finish`, {
        method: 'POST',
      }),
    onSuccess: (debate) => queryClient.setQueryData(keys.debate(id), debate),
  })
}

export function useDeleteDebate() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (id: string) =>
      api<void>(`/api/v1/debates/${encodeURIComponent(id)}`, { method: 'DELETE' }),
    onSuccess: (_, id) => {
      queryClient.removeQueries({ queryKey: keys.debate(id) })
      void queryClient.invalidateQueries({ queryKey: keys.debates })
    },
  })
}

export function useProfile() {
  return useQuery({
    queryKey: keys.profile,
    queryFn: () => api<ProfileOut>('/api/v1/profile'),
    // The profile is rebuilt a few seconds after a debate completes.
    refetchInterval: (query) =>
      query.state.data && query.state.data.debates_since_profile > 0 ? 4000 : false,
  })
}

export function useMemories() {
  return useQuery({
    queryKey: keys.memories,
    queryFn: () => api<MemoriesOut>('/api/v1/profile/memories'),
  })
}
