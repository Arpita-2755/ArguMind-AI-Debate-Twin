import { fetchEventSource } from '@microsoft/fetch-event-source'
import { useQueryClient } from '@tanstack/react-query'
import { useEffect } from 'react'
import { API_URL, tokenStore } from './client'
import { keys } from './hooks'
import type { DebateSummary } from './types'
import { isRunning } from './types'

class StopStream extends Error {}

/**
 * Follow GET /debates/{id}/events while a job runs. Each event patches
 * the cached debate's status and stage; the "done" event refetches the
 * full debate (new rounds, results). The endpoint needs the
 * Authorization header, which the browser's EventSource can't send, so
 * this uses fetch-event-source.
 */
export function useDebateEvents(debateId: string, active: boolean) {
  const queryClient = useQueryClient()

  useEffect(() => {
    if (!active) return

    const controller = new AbortController()
    const token = tokenStore.get()

    const patch = (summary: DebateSummary) =>
      queryClient.setQueryData(keys.debate(debateId), (old: unknown) =>
        old && typeof old === 'object' ? { ...old, ...summary } : old,
      )

    void fetchEventSource(`${API_URL}/api/v1/debates/${encodeURIComponent(debateId)}/events`, {
      signal: controller.signal,
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      openWhenHidden: true,
      onmessage(message) {
        if (!message.data) return
        const summary = JSON.parse(message.data) as DebateSummary

        // The job is over as soon as ANY event reports a non-running
        // status. Don't wait for "done": patching the status re-renders
        // the page, which unmounts this hook and aborts the stream before
        // "done" (sent right after) is read.
        const finished =
          message.event === 'done' || message.event === 'timeout' || !isRunning(summary.status)

        if (finished) {
          controller.abort()
          void queryClient.invalidateQueries({ queryKey: keys.debate(debateId) })
          void queryClient.invalidateQueries({ queryKey: keys.debates })
          if (summary.status === 'completed') {
            void queryClient.invalidateQueries({ queryKey: keys.profile })
            void queryClient.invalidateQueries({ queryKey: keys.memories })
          }
        }

        patch(summary)
      },
      onerror(error) {
        // Don't retry in a tight loop; useDebate's 5 s polling takes over.
        throw error instanceof StopStream ? error : new StopStream()
      },
    }).catch(() => undefined)

    return () => controller.abort()
  }, [debateId, active, queryClient])
}
