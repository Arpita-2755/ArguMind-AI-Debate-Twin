import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useMemories, useProfile } from '../api/hooks'
import type { HistoryPoint, MemoryType, ReasoningMemory } from '../api/types'
import { Delta, MeterList, StatTile } from '../components/Figures'
import { ScoreChart } from '../components/ScoreChart'
import { Card, EmptyState, ErrorBanner, SectionTitle, Spinner } from '../components/ui'

const MEMORY_GROUPS: { type: MemoryType; title: string }[] = [
  { type: 'weakness', title: 'Weaknesses' },
  { type: 'strength', title: 'Strengths' },
  { type: 'reasoning_pattern', title: 'Reasoning patterns' },
  { type: 'evidence_habit', title: 'Evidence habits' },
  { type: 'assumption', title: 'Assumptions' },
  { type: 'fallacy_tendency', title: 'Fallacy tendencies' },
  { type: 'preference', title: 'Preferences' },
]

function fmt(value: number | null | undefined) {
  return value === null || value === undefined ? '–' : value.toFixed(1)
}

function HistoryTable({ history }: { history: HistoryPoint[] }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <caption className="sr-only">Score history by debate</caption>
        <thead>
          <tr className="border-b border-hairline text-left text-ink-2">
            <th scope="col" className="py-2 pr-3 font-medium">#</th>
            <th scope="col" className="py-2 pr-3 font-medium">Debate</th>
            <th scope="col" className="py-2 pr-3 font-medium">Date</th>
            <th scope="col" className="py-2 pr-3 font-medium">Winner</th>
            <th scope="col" className="py-2 pr-3 text-right font-medium">Your reasoning</th>
            <th scope="col" className="py-2 pr-3 text-right font-medium">Logic*</th>
            <th scope="col" className="py-2 pr-3 text-right font-medium">Evidence*</th>
            <th scope="col" className="py-2 pr-3 text-right font-medium">Clarity*</th>
            <th scope="col" className="py-2 text-right font-medium">Persuasion*</th>
          </tr>
        </thead>
        <tbody className="tabular-nums">
          {history.map((point, i) => (
            <tr key={point.debate_id} className="border-b border-hairline last:border-0">
              <td className="py-2 pr-3 text-ink-2">{i + 1}</td>
              <td className="max-w-56 truncate py-2 pr-3">
                <Link to={`/debates/${point.debate_id}`} className="text-link underline-offset-2 hover:underline">
                  {point.topic}
                </Link>
              </td>
              <td className="py-2 pr-3 text-ink-2">{new Date(point.date).toLocaleDateString()}</td>
              <td className="py-2 pr-3 text-ink-2">{point.winner ?? '–'}</td>
              <td className="py-2 pr-3 text-right font-medium text-ink">{fmt(point.reasoning_score)}</td>
              <td className="py-2 pr-3 text-right text-ink-2">{fmt(point.logic_score)}</td>
              <td className="py-2 pr-3 text-right text-ink-2">{fmt(point.evidence_score)}</td>
              <td className="py-2 pr-3 text-right text-ink-2">{fmt(point.clarity_score)}</td>
              <td className="py-2 text-right text-ink-2">{fmt(point.persuasion_score)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-2 text-xs text-ink-2">* The judge’s scores for the debate as a whole, not only your side.</p>
    </div>
  )
}

function Memories({ memories }: { memories: ReasoningMemory[] }) {
  if (memories.length === 0) {
    return <EmptyState title="Nothing remembered yet">Finish a debate and ArguMind starts learning how you argue.</EmptyState>
  }

  return (
    <div className="space-y-6">
      {MEMORY_GROUPS.map(({ type, title }) => {
        const group = memories.filter((m) => m.memory_type === type)
        if (group.length === 0) return null
        return (
          <div key={type}>
            <h3 className="mb-2 text-sm font-medium text-ink">
              {title} <span className="font-normal text-ink-2">· confidence</span>
            </h3>
            <MeterList
              rows={group.map((memory) => ({
                key: memory.id,
                label: (
                  <span>
                    {memory.content}
                    {(memory.source_debate_count ?? 1) > 1 && (
                      <span className="text-ink-2"> · seen in {memory.source_debate_count} debates</span>
                    )}
                  </span>
                ),
                value: memory.confidence,
                display: `${Math.round(memory.confidence * 100)}%`,
              }))}
            />
          </div>
        )
      })}
    </div>
  )
}

export function ProfilePage() {
  const profile = useProfile()
  const memories = useMemories()
  const [showTable, setShowTable] = useState(false)

  if (profile.isPending) return <Spinner label="Loading profile" />
  if (profile.error) return <ErrorBanner>{profile.error.message}</ErrorBanner>

  const { history, debates_completed: completed, debates_since_profile: behind } = profile.data
  const dna = profile.data.profile

  const scored = history.filter((h) => h.reasoning_score !== null)
  const latest = scored.at(-1)?.reasoning_score ?? null
  const previous = scored.at(-2)?.reasoning_score ?? null
  const wins = history.filter((h) => h.winner?.toLowerCase() === 'user').length

  if (completed === 0) {
    return (
      <div className="space-y-4">
        <h1 className="text-2xl font-semibold text-ink">Your reasoning profile</h1>
        <EmptyState title="No completed debates yet">
          Your Debate DNA appears after your first judged debate.{' '}
          <Link to="/" className="text-link underline-offset-2 hover:underline">
            Start one
          </Link>
        </EmptyState>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-ink">Your reasoning profile</h1>
        <p className="mt-1 text-sm text-ink-2">How you argue, learned from {completed} judged {completed === 1 ? 'debate' : 'debates'}.</p>
      </div>

      <div className="grid gap-3 sm:grid-cols-3">
        <StatTile label="Debates completed" value={completed} />
        <StatTile
          label="Latest reasoning score"
          value={latest === null ? '–' : `${latest.toFixed(1)} / 10`}
          detail={latest !== null && previous !== null ? <><Delta value={latest - previous} /> vs previous debate</> : undefined}
        />
        <StatTile label="Debates won" value={`${wins} of ${completed}`} />
      </div>

      {behind > 0 && (
        <p className="flex items-center gap-2 text-sm text-ink-2" role="status">
          <Spinner /> Updating your profile with your latest debate…
        </p>
      )}

      {dna && (
        <Card>
          <SectionTitle hint={dna.reasoning_style?.join(' · ')}>Debate DNA</SectionTitle>
          <p className="leading-relaxed text-ink">{dna.profile_summary}</p>
          <div className="mt-5 grid gap-5 sm:grid-cols-2">
            {[
              ['Strengths', dna.reasoning_strengths],
              ['Weaknesses', dna.reasoning_weaknesses],
              ['Strongest patterns', dna.strongest_reasoning_patterns],
              ['Fallacy tendencies', dna.fallacy_tendencies],
            ].map(([title, items]) =>
              (items as string[]).length > 0 ? (
                <div key={title as string}>
                  <h3 className="text-sm font-medium text-ink">{title as string}</h3>
                  <ul className="mt-1 list-disc space-y-0.5 pl-5 text-sm text-ink-2">
                    {(items as string[]).map((item) => (
                      <li key={item}>{item}</li>
                    ))}
                  </ul>
                </div>
              ) : null,
            )}
          </div>
          <p className="mt-4 text-sm text-ink-2">
            Evidence style: <span className="text-ink">{dna.evidence_style}</span>
          </p>
        </Card>
      )}

      <Card>
        <div className="mb-3 flex items-start justify-between gap-3">
          <SectionTitle hint="The reasoning analyst's score for your side of each debate, 0–10. Debates are numbered in the order you finished them.">
            Reasoning score over time
          </SectionTitle>
          <button
            type="button"
            onClick={() => setShowTable(!showTable)}
            className="shrink-0 rounded-lg px-2 py-1 text-sm text-link hover:bg-surface-2"
            aria-pressed={showTable}
          >
            {showTable ? 'Show chart' : 'Show table'}
          </button>
        </div>
        {showTable ? (
          <HistoryTable history={history} />
        ) : (
          <ScoreChart
            title="Reasoning score over time"
            points={history.map((h) => ({
              id: h.debate_id,
              label: h.topic,
              date: h.date,
              value: h.reasoning_score ?? null,
            }))}
          />
        )}
      </Card>

      <Card>
        <SectionTitle hint="What ArguMind remembers and uses to challenge you. Confidence grows each time a trait shows up again.">
          Memories
        </SectionTitle>
        {memories.isPending ? (
          <Spinner label="Loading memories" />
        ) : memories.error ? (
          <ErrorBanner>{memories.error.message}</ErrorBanner>
        ) : (
          <Memories memories={memories.data.items} />
        )}
      </Card>
    </div>
  )
}
