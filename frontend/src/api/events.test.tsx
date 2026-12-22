import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { awaitingRoundTwo, processingTurn } from '../test/fixtures'
import { keys, useDebate } from './hooks'
import type { DebateDetail } from './types'
import { isRunning } from './types'
import { useDebateEvents } from './events'

type Options = { onmessage: (m: { event: string; data: string }) => void; signal: AbortSignal }

const streams: Options[] = []

vi.mock('@microsoft/fetch-event-source', () => ({
  fetchEventSource: (_url: string, options: Options) => {
    streams.push(options)
    return new Promise(() => {})
  },
}))

function Page() {
  const debate = useDebate('d1')
  useDebateEvents('d1', debate.data ? isRunning(debate.data.status) : false)
  return <p>{debate.data?.status}</p>
}

describe('useDebateEvents', () => {
  it('refetches when a progress event reports the job finished, without waiting for "done"', async () => {
    // Before the turn: no rounds yet.
    let served: DebateDetail = { ...processingTurn, rounds: [], current_round: 1 }
    const fetchMock = vi.fn(async () => new Response(JSON.stringify(served), { status: 200 }))
    vi.stubGlobal('fetch', fetchMock)

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    render(
      <QueryClientProvider client={client}>
        <Page />
      </QueryClientProvider>,
    )

    await waitFor(() => expect(streams).toHaveLength(1))

    // The server finished the turn; the stream reports it as "progress".
    served = awaitingRoundTwo
    // Exactly the DebateSummary fields the /events endpoint sends.
    const summary = {
      id: 'd1',
      topic: awaitingRoundTwo.topic,
      user_stance: 'Support',
      ai_stance: 'Oppose',
      status: 'awaiting_argument',
      stage: null,
      error: null,
      current_round: 2,
      total_rounds: 2,
      winner: null,
      created_at: awaitingRoundTwo.created_at,
      updated_at: awaitingRoundTwo.updated_at,
    }
    streams[0].onmessage({ event: 'progress', data: JSON.stringify(summary) })

    // The full debate (with the new round) is fetched again...
    await waitFor(() => expect(client.getQueryData<DebateDetail>(keys.debate('d1'))?.rounds).toHaveLength(1))
    expect(client.getQueryData<DebateDetail>(keys.debate('d1'))?.can_submit_turn).toBe(true)
    // ...and the stream is closed.
    expect(streams[0].signal.aborted).toBe(true)
  })
})
