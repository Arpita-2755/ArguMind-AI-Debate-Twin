import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it } from 'vitest'
import { tokenStore } from '../api/client'
import type { DebateDetail } from '../api/types'
import { awaitingRoundTwo, completed, processingTurn, user } from '../test/fixtures'
import { mockApi, renderAt } from '../test/render'
import { DebatePage } from './DebatePage'

function showDebate(debate: DebateDetail, onTurn?: (body: unknown) => DebateDetail) {
  return mockApi((url, init) => {
    if (url.endsWith('/auth/me')) return { body: user }
    if (url.endsWith('/turns') && init.method === 'POST') {
      return { status: 202, body: onTurn?.(JSON.parse(String(init.body))) }
    }
    if (url.endsWith('/debates/d1')) return { body: debate }
    return undefined
  })
}

const renderDebate = () => renderAt('/debates/d1', [{ path: '/debates/:id', element: <DebatePage /> }])

beforeEach(() => tokenStore.set('tok'))

describe('DebatePage', () => {
  it('renders a round: argument, fact check, opponent with citations, tools', async () => {
    showDebate(awaitingRoundTwo)
    renderDebate()

    const round = await screen.findByRole('article', { name: 'Round 1' })
    const r = within(round)

    expect(r.getByText('Copilot writes 95 percent of code.')).toBeInTheDocument()

    // Fact check: icon + label, sources, unsafe URL not linked.
    expect(r.getByText('Misleading')).toBeInTheDocument()
    expect(r.getByRole('link', { name: 'github.blog' })).toHaveAttribute('href', 'https://github.blog/research')
    expect(r.queryByRole('link', { name: /javascript/ })).toBeNull()
    expect(r.getByText('javascript:alert(1)')).toBeInTheDocument()

    // [E1] links to the first evidence source; markdown is stripped.
    expect(r.getByRole('link', { name: 'Evidence 1: Wikipedia: Jevons paradox' })).toHaveAttribute(
      'href',
      'https://en.wikipedia.org/wiki/Jevons_paradox',
    )
    // E2 is a local file: shown, not linked. E9 doesn't exist.
    expect(r.queryByRole('link', { name: /Evidence 2/ })).toBeNull()
    expect(r.getByTitle('Evidence 2: jevons.md')).toBeInTheDocument()
    expect(r.getByTitle('Evidence 9')).toBeInTheDocument()
    expect(r.getByText(/That figure is not supported/)).toBeInTheDocument()
    expect(r.queryByText(/\*\*/)).toBeNull()

    expect(r.getByText('1 tool call')).toBeInTheDocument()
  })

  it('sends the final argument and shows progress', async () => {
    const calls = showDebate(awaitingRoundTwo, () => processingTurn)
    renderDebate()

    const box = await screen.findByLabelText(/Your argument for round 2 \(final round\)/)
    const send = screen.getByRole('button', { name: 'Send final argument' })
    expect(send).toBeDisabled()

    await userEvent.type(box, '  Accountability needs humans.  ')
    await userEvent.click(send)

    await waitFor(() => expect(calls.some((c) => c.url.endsWith('/turns'))).toBe(true))
    const turn = calls.find((c) => c.url.endsWith('/turns'))!
    expect(JSON.parse(String(turn.init.body))).toEqual({ argument: 'Accountability needs humans.' })

    // 202 response: composer replaced by the stage list.
    expect(await screen.findByRole('status')).toHaveTextContent('Retrieving evidence')
    expect(screen.queryByLabelText(/Your argument/)).toBeNull()
    expect(screen.getByText('Fact-checking your claims').closest('li')).toHaveTextContent('(done)')
  })

  it('shows the judged result', async () => {
    showDebate(completed)
    renderDebate()

    expect(await screen.findByRole('heading', { name: 'Opponent won' })).toBeInTheDocument()
    expect(screen.getByText('The opponent dismantled the statistics.')).toBeInTheDocument()
    expect(screen.getByText(/for the debate as a whole/)).toBeInTheDocument()
    expect(screen.getAllByRole('meter')).toHaveLength(4)
    expect(screen.getByText(/updated 17 memories/)).toBeInTheDocument()
    expect(screen.queryByLabelText(/Your argument/)).toBeNull()
  })

  it('shows a turn error so the user can resend', async () => {
    showDebate({ ...awaitingRoundTwo, error: 'All AI providers are busy or out of free quota right now.' })
    renderDebate()

    expect(await screen.findByRole('alert')).toHaveTextContent('busy or out of free quota')
    expect(screen.getByLabelText(/Your argument/)).toBeInTheDocument()
  })

  it('says when a debate does not exist', async () => {
    mockApi((url) => (url.endsWith('/auth/me') ? { body: user } : { status: 404, body: { detail: 'Debate not found.' } }))
    renderDebate()

    expect(await screen.findByRole('alert')).toHaveTextContent('Debate not found.')
  })
})
