import type { DebateStatus } from '../api/types'
import { isRunning } from '../api/types'

const LABELS: Record<DebateStatus, string> = {
  preparing: 'Preparing',
  awaiting_argument: 'Your turn',
  processing_turn: 'Opponent thinking',
  finishing: 'Judging',
  completed: 'Completed',
  finish_failed: 'Judging failed',
  failed: 'Failed',
}

export function StatusChip({ status }: { status: DebateStatus }) {
  const running = isRunning(status)
  const problem = status === 'failed' || status === 'finish_failed'

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full bg-surface-2 px-2 py-0.5 text-xs font-medium ${
        problem ? 'text-critical-text' : 'text-ink-2'
      }`}
    >
      {running && <span aria-hidden="true" className="size-1.5 animate-pulse rounded-full bg-accent" />}
      {LABELS[status]}
    </span>
  )
}
