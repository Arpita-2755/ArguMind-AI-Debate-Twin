import type { ClaimCheck, FactCheckReport, Verdict } from '../api/types'
import { SourceLink } from './SourceLink'

// Status colours are reserved for meaning and always ship with an icon
// and a word, so a verdict never depends on colour alone.
const VERDICTS: Record<Verdict, { label: string; icon: string; dot: string }> = {
  supported: { label: 'Supported', icon: '✓', dot: 'bg-good' },
  contradicted: { label: 'Contradicted', icon: '✕', dot: 'bg-critical' },
  misleading: { label: 'Misleading', icon: '!', dot: 'bg-serious' },
  unverified: { label: 'Unverified', icon: '?', dot: 'bg-neutral-status' },
}

export function VerdictBadge({ verdict }: { verdict: Verdict }) {
  const style = VERDICTS[verdict]
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full bg-surface-2 px-2 py-0.5 text-xs font-medium text-ink">
      <span
        aria-hidden="true"
        className={`inline-flex size-4 items-center justify-center rounded-full text-[10px] font-bold text-white ${style.dot}`}
      >
        {style.icon}
      </span>
      {style.label}
    </span>
  )
}

function Claim({ check }: { check: ClaimCheck }) {
  return (
    <li className="py-2">
      <div className="flex flex-wrap items-start gap-2">
        <VerdictBadge verdict={check.verdict} />
        <span className="text-sm text-ink">“{check.claim}”</span>
      </div>
      <p className="mt-1 text-sm text-ink-2">{check.explanation}</p>
      {(check.sources ?? []).length > 0 && (
        <ul className="mt-1 flex flex-wrap gap-x-3 gap-y-1 text-xs">
          {(check.sources ?? []).map((source) => (
            <li key={source}>
              <SourceLink source={source} />
            </li>
          ))}
        </ul>
      )}
    </li>
  )
}

export function FactCheckPanel({ report }: { report: FactCheckReport }) {
  const checks = report.checks ?? []
  if (checks.length === 0) return null

  return (
    <details className="group rounded-lg bg-surface-2 px-3 py-2" open>
      <summary className="cursor-pointer text-xs font-medium text-ink-2 select-none">
        Fact check · {checks.length} {checks.length === 1 ? 'claim' : 'claims'}
      </summary>
      <ul className="divide-y divide-hairline">
        {checks.map((check) => (
          <Claim key={check.claim} check={check} />
        ))}
      </ul>
    </details>
  )
}
