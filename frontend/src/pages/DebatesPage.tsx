import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ApiError } from '../api/client'
import { useCreateDebate, useDebates } from '../api/hooks'
import type { DebateOptions } from '../api/types'
import { StatusChip } from '../components/StatusChip'
import { winnerLabel } from '../lib/format'
import { Button, Card, EmptyState, ErrorBanner, SectionTitle, Spinner, TextField } from '../components/ui'

const EXAMPLES = [
  'Should AI replace software engineers?',
  'Should social media be banned for under-16s?',
  'Is nuclear power essential to fight climate change?',
]

const OPTION_LABELS: { key: keyof DebateOptions; label: string; hint: string }[] = [
  { key: 'fact_check', label: 'Fact-check my claims', hint: 'Checks numbers and facts you state' },
  { key: 'opponent_tools', label: 'Opponent can look things up', hint: 'Up to 2 tool calls per reply' },
  { key: 'web_search', label: 'Web search', hint: 'DuckDuckGo, for recent facts' },
  { key: 'wikipedia', label: 'Wikipedia', hint: 'Fallback evidence for the topic' },
]

function NewDebateForm() {
  const navigate = useNavigate()
  const create = useCreateDebate()

  const [topic, setTopic] = useState('')
  const [side, setSide] = useState<'for' | 'against'>('for')
  const [rounds, setRounds] = useState(3)
  const [options, setOptions] = useState<DebateOptions>({
    fact_check: true,
    opponent_tools: true,
    web_search: true,
    wikipedia: true,
  })

  function onSubmit(event: FormEvent) {
    event.preventDefault()
    create.mutate(
      { topic: topic.trim(), side, rounds, options },
      { onSuccess: (debate) => navigate(`/debates/${debate.id}`) },
    )
  }

  return (
    <Card>
      <SectionTitle hint="Pick a side. The AI argues the other one, and a judge scores the debate at the end.">
        Start a debate
      </SectionTitle>

      <form onSubmit={onSubmit} className="space-y-4">
        <TextField
          label="Topic"
          placeholder="Should AI replace software engineers?"
          required
          minLength={5}
          maxLength={200}
          value={topic}
          onChange={(e) => setTopic(e.target.value)}
        />
        <div className="flex flex-wrap gap-2 text-xs">
          {EXAMPLES.map((example) => (
            <button
              key={example}
              type="button"
              onClick={() => setTopic(example)}
              className="rounded-full bg-surface-2 px-2.5 py-1 text-ink-2 hover:text-ink"
            >
              {example}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap gap-6">
          <fieldset>
            <legend className="mb-1 text-sm font-medium text-ink">Your side</legend>
            <div className="inline-flex rounded-lg bg-surface-2 p-1">
              {(['for', 'against'] as const).map((value) => (
                <label
                  key={value}
                  className={`cursor-pointer rounded-md px-3 py-1 text-sm ${
                    side === value ? 'bg-surface font-medium text-ink shadow-sm' : 'text-ink-2'
                  }`}
                >
                  <input
                    type="radio"
                    name="side"
                    value={value}
                    checked={side === value}
                    onChange={() => setSide(value)}
                    className="sr-only"
                  />
                  {value === 'for' ? 'For' : 'Against'}
                </label>
              ))}
            </div>
          </fieldset>

          <div>
            <label htmlFor="rounds" className="mb-1 block text-sm font-medium text-ink">
              Rounds
            </label>
            <select
              id="rounds"
              value={rounds}
              onChange={(e) => setRounds(Number(e.target.value))}
              className="rounded-lg bg-surface px-3 py-1.5 text-sm text-ink ring-1 ring-border"
            >
              {[1, 2, 3, 4, 5].map((n) => (
                <option key={n} value={n}>
                  {n}
                </option>
              ))}
            </select>
          </div>
        </div>

        <details className="text-sm">
          <summary className="cursor-pointer text-ink-2 select-none">Tools and evidence</summary>
          <div className="mt-3 grid gap-2 sm:grid-cols-2">
            {OPTION_LABELS.map(({ key, label, hint }) => (
              <label key={key} className="flex items-start gap-2">
                <input
                  type="checkbox"
                  checked={options[key] ?? true}
                  onChange={(e) => setOptions({ ...options, [key]: e.target.checked })}
                  className="mt-0.5 accent-[var(--accent)]"
                />
                <span>
                  <span className="text-ink">{label}</span>
                  <span className="block text-xs text-ink-2">{hint}</span>
                </span>
              </label>
            ))}
          </div>
        </details>

        {create.error && (
          <ErrorBanner>{create.error instanceof ApiError ? create.error.message : 'Could not start the debate.'}</ErrorBanner>
        )}

        <Button type="submit" busy={create.isPending}>
          Start debate
        </Button>
      </form>
    </Card>
  )
}

function DebateHistory() {
  const debates = useDebates()

  if (debates.isPending) return <Spinner label="Loading debates" />

  if (debates.error) return <ErrorBanner>{debates.error.message}</ErrorBanner>

  const items = debates.data.items

  if (items.length === 0) {
    return <EmptyState title="No debates yet">Your debates will appear here.</EmptyState>
  }

  return (
    <ul className="divide-y divide-hairline overflow-hidden rounded-xl bg-surface ring-1 ring-border">
      {items.map((debate) => (
        <li key={debate.id}>
          <Link
            to={`/debates/${debate.id}`}
            className="flex flex-col gap-1 px-4 py-3 hover:bg-surface-2 sm:flex-row sm:items-center sm:gap-4"
          >
            <div className="min-w-0 flex-1">
              <div className="truncate font-medium text-ink">{debate.topic}</div>
              <div className="text-xs text-ink-2">
                You: {debate.user_stance} · {new Date(debate.created_at).toLocaleDateString()} · Round{' '}
                {Math.min(debate.current_round, debate.total_rounds)} of {debate.total_rounds}
              </div>
            </div>
            <div className="flex items-center gap-2">
              {winnerLabel(debate.winner) && <span className="text-xs text-ink-2">{winnerLabel(debate.winner)}</span>}
              <StatusChip status={debate.status} />
            </div>
          </Link>
        </li>
      ))}
    </ul>
  )
}

export function DebatesPage() {
  return (
    <div className="space-y-8">
      <NewDebateForm />
      <div>
        <SectionTitle>Your debates</SectionTitle>
        <DebateHistory />
      </div>
    </div>
  )
}
