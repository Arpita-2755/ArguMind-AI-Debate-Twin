import { useState } from 'react'
import type { FormEvent, KeyboardEvent } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ApiError } from '../api/client'
import { useDebateEvents } from '../api/events'
import { useDebate, useDeleteDebate, useFinishDebate, useSubmitTurn } from '../api/hooks'
import type { DebateDetail, DebateResult, DebateStatus, RoundOut } from '../api/types'
import { isRunning } from '../api/types'
import { MeterList } from '../components/Figures'
import { OpponentText } from '../components/OpponentText'
import { SourceLink } from '../components/SourceLink'
import { StatusChip } from '../components/StatusChip'
import { winnerLabel } from '../lib/format'
import { FactCheckPanel } from '../components/Verdict'
import { Button, Card, ErrorBanner, SectionTitle, Spinner, TextArea } from '../components/ui'

// Must match app/debate_runner.py Stage.
const STAGES: Partial<Record<DebateStatus, string[]>> = {
  preparing: ['Recalling what ArguMind knows about you', 'Moderator is planning the debate'],
  processing_turn: ['Fact-checking your claims', 'Retrieving evidence', 'Opponent is replying'],
  finishing: [
    'Judge is scoring the debate',
    'Reflecting on your reasoning',
    'Updating your reasoning fingerprint',
    'Saving what ArguMind learned',
  ],
}

const MAX_ARGUMENT = 3000

function StageProgress({ status, stage }: { status: DebateStatus; stage: string | null }) {
  const stages = STAGES[status] ?? []
  const current = stage ? stages.indexOf(stage) : -1

  return (
    <Card className="border-l-4 border-accent">
      <div className="flex items-center gap-2 text-sm font-medium text-ink" role="status" aria-live="polite">
        <Spinner />
        {stage && stage !== 'Queued' ? stage : 'Starting…'}
      </div>
      <ol className="mt-3 space-y-1 text-sm">
        {stages.map((name, i) => {
          const done = current > i
          const now = current === i
          return (
            <li key={name} className={`flex items-center gap-2 ${now ? 'text-ink' : 'text-ink-2'}`}>
              <span aria-hidden="true" className="w-4 text-center">
                {done ? '✓' : now ? '•' : '○'}
              </span>
              {name}
              <span className="sr-only">{done ? ' (done)' : now ? ' (in progress)' : ''}</span>
            </li>
          )
        })}
      </ol>
      {status === 'processing_turn' && (
        <p className="mt-3 text-xs text-ink-2">A turn usually takes 20–70 seconds on free AI providers.</p>
      )}
    </Card>
  )
}

function ToolsUsed({ round }: { round: RoundOut }) {
  const tools = round.tools_used ?? []
  if (tools.length === 0) return null

  return (
    <details className="text-xs text-ink-2">
      <summary className="cursor-pointer select-none">
        {tools.length} tool {tools.length === 1 ? 'call' : 'calls'}
      </summary>
      <ul className="mt-2 space-y-1">
        {tools.map((tool, i) => (
          <li key={i} className="font-mono">
            <span className="text-ink">{tool.agent ?? 'Agent'}</span> → {tool.tool_name}(
            {Object.values(tool.arguments ?? {})
              .map((value) => JSON.stringify(value))
              .join(', ')}
            ) {tool.ok ? '' : '· failed'} · {(tool.duration_ms / 1000).toFixed(1)}s
          </li>
        ))}
      </ul>
    </details>
  )
}

function Round({ round, total }: { round: RoundOut; total: number }) {
  const sources = round.evidence_sources ?? []

  return (
    <article className="space-y-3" aria-label={`Round ${round.round_number}`}>
      <div className="text-xs font-medium tracking-wide text-ink-2 uppercase">
        Round {round.round_number} of {total} · {round.phase}
      </div>

      <div className="ml-auto max-w-[90%] rounded-2xl rounded-tr-sm bg-surface-2 px-4 py-3">
        <div className="mb-1 text-xs font-medium text-ink-2">You</div>
        <p className="leading-relaxed whitespace-pre-wrap text-ink">{round.user_argument}</p>
      </div>

      {round.fact_check && <FactCheckPanel report={round.fact_check} />}

      {round.opponent_argument && (
        <div className="max-w-[95%] rounded-2xl rounded-tl-sm bg-surface px-4 py-3 ring-1 ring-border">
          <div className="mb-1 text-xs font-medium text-ink-2">Opponent</div>
          <div className="text-ink">
            <OpponentText text={round.opponent_argument} sources={sources} />
          </div>
          {sources.length > 0 && (
            <ol className="mt-3 space-y-0.5 border-t border-hairline pt-2 text-xs">
              {sources.map((source, i) => (
                <li key={i} className="flex gap-1.5">
                  <span className="text-ink-2">E{i + 1}</span>
                  <SourceLink source={source} />
                </li>
              ))}
            </ol>
          )}
          <div className="mt-2">
            <ToolsUsed round={round} />
          </div>
        </div>
      )}
    </article>
  )
}

function Composer({ debate }: { debate: DebateDetail }) {
  const submit = useSubmitTurn(debate.id)
  const finish = useFinishDebate(debate.id)
  const [argument, setArgument] = useState('')

  const isLast = debate.rounds.length + 1 >= debate.total_rounds

  function send(event?: FormEvent) {
    event?.preventDefault()
    const text = argument.trim()
    if (!text || submit.isPending) return
    submit.mutate(text, { onSuccess: () => setArgument('') })
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) send()
  }

  const error = submit.error ?? finish.error

  return (
    <Card>
      <form onSubmit={send} className="space-y-3">
        <TextArea
          label={`Your argument for round ${debate.current_round}${isLast ? ' (final round)' : ''}`}
          value={argument}
          maxLength={MAX_ARGUMENT}
          onChange={(e) => setArgument(e.target.value)}
          onKeyDown={onKeyDown}
          placeholder="Make your case. Numbers and facts you state will be checked."
          hint={
            <span className="flex justify-between">
              <span>Ctrl+Enter to send</span>
              <span className="tabular-nums">
                {argument.length}/{MAX_ARGUMENT}
              </span>
            </span>
          }
          autoFocus
        />
        {error && <ErrorBanner>{error instanceof ApiError ? error.message : 'Something went wrong.'}</ErrorBanner>}
        <div className="flex flex-wrap items-center gap-2">
          <Button type="submit" busy={submit.isPending} disabled={!argument.trim()}>
            {isLast ? 'Send final argument' : 'Send argument'}
          </Button>
          {debate.can_finish && (
            <Button type="button" variant="ghost" busy={finish.isPending} onClick={() => finish.mutate()}>
              End debate and judge now
            </Button>
          )}
        </div>
      </form>
    </Card>
  )
}

function List({ title, items }: { title: string; items: string[] | undefined }) {
  if (!items || items.length === 0) return null
  return (
    <div>
      <h3 className="text-sm font-medium text-ink">{title}</h3>
      <ul className="mt-1 list-disc space-y-0.5 pl-5 text-sm text-ink-2">
        {items.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </div>
  )
}

function ResultView({ result }: { result: DebateResult }) {
  const judge = result.judge
  if (!judge) return null

  const scores = [
    ['Logic', judge.logic_score],
    ['Evidence', judge.evidence_score],
    ['Clarity', judge.clarity_score],
    ['Persuasion', judge.persuasion_score],
  ] as const

  return (
    <div className="space-y-4">
      <Card>
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h2 className="text-2xl font-semibold text-ink">{winnerLabel(judge.winner)}</h2>
          {result.fingerprint && (
            <div className="text-sm text-ink-2">
              Your reasoning score{' '}
              <span className="text-lg font-semibold text-ink">
                {result.fingerprint.overall_reasoning_score.toFixed(1)}
              </span>{' '}
              / 10
            </div>
          )}
        </div>
        <p className="mt-2 leading-relaxed text-ink">{judge.summary}</p>

        <div className="mt-5">
          <h3 className="mb-2 text-sm font-medium text-ink">
            Judge’s scores <span className="font-normal text-ink-2">(for the debate as a whole)</span>
          </h3>
          <MeterList
            rows={scores.map(([label, value]) => ({
              key: label,
              label,
              value: value / 10,
              display: value.toFixed(1),
            }))}
          />
        </div>

        <div className="mt-5 grid gap-4 sm:grid-cols-2">
          <List title="Strengths" items={judge.strengths} />
          <List title="Weaknesses" items={judge.weaknesses} />
        </div>
      </Card>

      {result.reflection && (
        <Card>
          <SectionTitle hint="How you argued in this debate.">Reflection</SectionTitle>
          <p className="leading-relaxed text-ink">{result.reflection.summary}</p>
          <div className="mt-4 grid gap-4 sm:grid-cols-2">
            <List title="Patterns" items={result.reflection.reasoning_patterns} />
            <List title="Assumptions" items={result.reflection.assumptions} />
            <List title="Possible fallacies" items={result.reflection.fallacies} />
          </div>
          <p className="mt-4 text-sm text-ink-2">
            ArguMind updated {result.memories_updated ?? 0} memories about how you reason.{' '}
            <Link to="/profile" className="text-link underline-offset-2 hover:underline">
              See your profile
            </Link>
          </p>
        </Card>
      )}
    </div>
  )
}

export function DebatePage() {
  const { id = '' } = useParams()
  const navigate = useNavigate()
  const debate = useDebate(id)
  const remove = useDeleteDebate()
  const finish = useFinishDebate(id)

  const running = debate.data ? isRunning(debate.data.status) : false
  useDebateEvents(id, running)

  if (debate.isPending) return <Spinner label="Loading debate" />

  if (debate.error) {
    return (
      <ErrorBanner>
        {debate.error instanceof ApiError && debate.error.status === 404 ? 'Debate not found.' : debate.error.message}{' '}
        <Link to="/" className="underline">
          Back to debates
        </Link>
      </ErrorBanner>
    )
  }

  const data = debate.data
  const plan = data.plan

  return (
    <div className="space-y-6">
      <header>
        <Link to="/" className="text-sm text-ink-2 hover:text-ink">
          ← Debates
        </Link>
        <h1 className="mt-2 text-2xl font-semibold text-ink">{data.topic}</h1>
        <div className="mt-2 flex flex-wrap items-center gap-2 text-sm text-ink-2">
          <StatusChip status={data.status} />
          <span>
            You: <strong className="font-medium text-ink">{data.user_stance}</strong> · AI:{' '}
            <strong className="font-medium text-ink">{data.ai_stance}</strong> · {data.total_rounds}{' '}
            {data.total_rounds === 1 ? 'round' : 'rounds'}
          </span>
        </div>
        {plan && (
          <details className="mt-3 text-sm">
            <summary className="cursor-pointer text-ink-2 select-none">
              Moderator’s plan · {plan.category} · {plan.difficulty}
            </summary>
            <p className="mt-2 leading-relaxed text-ink-2">{plan.strategy}</p>
          </details>
        )}
      </header>

      {data.rounds.map((round) => (
        <Round key={round.round_number} round={round} total={data.total_rounds} />
      ))}

      {data.error && !running && <ErrorBanner>{data.error}</ErrorBanner>}

      {running && <StageProgress status={data.status} stage={data.stage} />}

      {data.can_submit_turn && <Composer debate={data} />}

      {data.status === 'finish_failed' && (
        <Button busy={finish.isPending} onClick={() => finish.mutate()}>
          Try judging again
        </Button>
      )}

      {data.result && <ResultView result={data.result} />}

      {!running && (
        <div className="border-t border-hairline pt-4">
          <Button
            variant="danger"
            busy={remove.isPending}
            onClick={() => {
              if (window.confirm('Delete this debate? What ArguMind learned from it is kept.')) {
                remove.mutate(id, { onSuccess: () => navigate('/') })
              }
            }}
          >
            Delete debate
          </Button>
        </div>
      )}
    </div>
  )
}
