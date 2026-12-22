import type { ReactNode } from 'react'

/** Stat tile: label, value (proportional figures), optional delta line. */
export function StatTile({
  label,
  value,
  detail,
}: {
  label: string
  value: ReactNode
  detail?: ReactNode
}) {
  return (
    <div className="rounded-xl bg-surface p-4 ring-1 ring-border">
      <div className="text-sm text-ink-2">{label}</div>
      <div className="mt-1 text-3xl font-semibold text-ink">{value}</div>
      {detail && <div className="mt-1 text-xs text-ink-2">{detail}</div>}
    </div>
  )
}

/** Signed change, with direction in words and arrow, not colour alone. */
export function Delta({ value, unit = '' }: { value: number; unit?: string }) {
  if (value === 0) return <span>No change{unit && ` ${unit}`}</span>

  const up = value > 0
  return (
    <span className={up ? 'text-good-text' : 'text-critical-text'}>
      <span aria-hidden="true">{up ? '▲' : '▼'}</span> {up ? '+' : ''}
      {value.toFixed(1)}
      {unit && ` ${unit}`}
    </span>
  )
}

/**
 * Meter list: one ratio per row, bars aligned. Fill is the accent; the
 * track is a lighter step of the same ramp so state reads across the bar.
 */
export function MeterList({
  rows,
}: {
  rows: { key: string; label: ReactNode; value: number; display: string }[]
}) {
  return (
    <ul className="space-y-3">
      {rows.map((row) => (
        <li key={row.key} className="grid grid-cols-1 gap-1 sm:grid-cols-[1fr_9rem_3rem] sm:items-center sm:gap-3">
          <div className="text-sm text-ink">{row.label}</div>
          <div
            role="meter"
            aria-valuemin={0}
            aria-valuemax={1}
            aria-valuenow={row.value}
            aria-valuetext={row.display}
            className="h-2 overflow-hidden rounded-full bg-accent-wash"
          >
            <div
              className="h-full rounded-full bg-accent"
              style={{ width: `${Math.max(0, Math.min(1, row.value)) * 100}%` }}
            />
          </div>
          <div className="text-right text-sm text-ink-2 tabular-nums">{row.display}</div>
        </li>
      ))}
    </ul>
  )
}
