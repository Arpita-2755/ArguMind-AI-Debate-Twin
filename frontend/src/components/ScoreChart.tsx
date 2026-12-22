import { useEffect, useRef, useState } from 'react'
import type { KeyboardEvent, PointerEvent } from 'react'

export type ScorePoint = {
  id: string
  label: string // debate topic
  date: string // ISO date
  value: number | null
}

const HEIGHT = 200 // plot area
const AXIS_BAND = 28 // x-axis labels live inside the container height
const PAD = { top: 16, right: 56, bottom: AXIS_BAND, left: 32 }
const TICKS = [0, 2, 4, 6, 8, 10]

function formatDate(iso: string) {
  return new Date(iso).toLocaleDateString(undefined, { day: 'numeric', month: 'short' })
}

/**
 * One series (the user's reasoning score, 0-10) over debates. Single
 * series, so no legend box: the title names it. Line 2px, dots r=4 with
 * a 2px surface ring, hairline grid, end value labelled, crosshair +
 * tooltip on hover and on arrow keys. The table view is the accessible
 * twin and is rendered by the page.
 */
export function ScoreChart({ points, title }: { points: ScorePoint[]; title: string }) {
  const containerRef = useRef<HTMLDivElement>(null)
  const [width, setWidth] = useState(640)
  const [active, setActive] = useState<number | null>(null)

  useEffect(() => {
    const element = containerRef.current
    if (!element) return
    const observer = new ResizeObserver(([entry]) => setWidth(Math.max(280, entry.contentRect.width)))
    observer.observe(element)
    return () => observer.disconnect()
  }, [])

  const plotWidth = width - PAD.left - PAD.right
  const x = (i: number) =>
    PAD.left + (points.length === 1 ? plotWidth / 2 : (i / (points.length - 1)) * plotWidth)
  const y = (v: number) => PAD.top + HEIGHT - (v / 10) * HEIGHT

  // Break the line where a debate has no score.
  const segments: { i: number; v: number }[][] = []
  points.forEach((point, i) => {
    if (point.value === null) {
      segments.push([])
      return
    }
    if (segments.length === 0) segments.push([])
    segments[segments.length - 1].push({ i, v: point.value })
  })
  const lines = segments.filter((s) => s.length > 0)

  let lastIndex = -1
  for (let i = points.length - 1; i >= 0; i--) {
    if (points[i].value !== null) {
      lastIndex = i
      break
    }
  }

  // Thin x labels so they never collide (~70px each).
  const labelEvery = Math.max(1, Math.ceil(points.length / Math.max(1, Math.floor(plotWidth / 70))))

  function nearest(clientX: number, rect: DOMRect) {
    const px = clientX - rect.left
    let best = 0
    points.forEach((_, i) => {
      if (Math.abs(x(i) - px) < Math.abs(x(best) - px)) best = i
    })
    return best
  }

  function onPointerMove(event: PointerEvent<SVGSVGElement>) {
    setActive(nearest(event.clientX, event.currentTarget.getBoundingClientRect()))
  }

  function onKeyDown(event: KeyboardEvent<SVGSVGElement>) {
    if (event.key === 'ArrowRight' || event.key === 'ArrowLeft') {
      event.preventDefault()
      const step = event.key === 'ArrowRight' ? 1 : -1
      setActive((current) =>
        Math.min(points.length - 1, Math.max(0, (current ?? (step > 0 ? -1 : points.length)) + step)),
      )
    } else if (event.key === 'Escape') {
      setActive(null)
    }
  }

  const activePoint = active !== null ? points[active] : null

  // Beside the crosshair, never on top of the point being read: to the
  // right on the left half of the chart, to the left on the right half.
  const TOOLTIP_WIDTH = 176
  const tooltipLeft =
    active === null
      ? 0
      : x(active) < width / 2
        ? x(active) + 12
        : x(active) - 12 - TOOLTIP_WIDTH

  return (
    <div ref={containerRef} className="relative w-full" style={{ height: HEIGHT + PAD.top + PAD.bottom }}>
      <svg
        width={width}
        height={HEIGHT + PAD.top + PAD.bottom}
        role="img"
        aria-label={`${title}. ${points.length} debates. Use the left and right arrow keys to read each point.`}
        tabIndex={0}
        className="block touch-none select-none"
        onPointerMove={onPointerMove}
        onPointerLeave={() => setActive(null)}
        onKeyDown={onKeyDown}
        onBlur={() => setActive(null)}
      >
        {/* Grid and y ticks: hairline, solid, recessive. */}
        {TICKS.map((tick) => (
          <g key={tick}>
            <line
              x1={PAD.left}
              x2={width - PAD.right}
              y1={y(tick)}
              y2={y(tick)}
              stroke={tick === 0 ? 'var(--axis)' : 'var(--hairline)'}
              strokeWidth={1}
            />
            <text x={PAD.left - 8} y={y(tick)} dy="0.32em" textAnchor="end" className="fill-ink-2 text-[11px] tabular-nums">
              {tick}
            </text>
          </g>
        ))}

        {/* X labels. */}
        {points.map((point, i) =>
          i % labelEvery === 0 || i === points.length - 1 ? (
            <text
              key={point.id}
              x={x(i)}
              y={PAD.top + HEIGHT + 18}
              textAnchor="middle"
              className="fill-ink-2 text-[11px]"
            >
              #{i + 1}
            </text>
          ) : null,
        )}

        {/* Area wash and line, per unbroken run. */}
        {lines.map((run, r) => {
          const path = run.map((p, k) => `${k === 0 ? 'M' : 'L'}${x(p.i)},${y(p.v)}`).join(' ')
          const area = `${path} L${x(run[run.length - 1].i)},${y(0)} L${x(run[0].i)},${y(0)} Z`
          return (
            <g key={r}>
              {run.length > 1 && <path d={area} fill="var(--accent)" opacity={0.1} />}
              <path d={path} fill="none" stroke="var(--accent)" strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />
            </g>
          )
        })}

        {/* Crosshair. */}
        {active !== null && (
          <line x1={x(active)} x2={x(active)} y1={PAD.top} y2={PAD.top + HEIGHT} stroke="var(--axis)" strokeWidth={1} />
        )}

        {/* Markers with a 2px surface ring. */}
        {points.map((point, i) =>
          point.value === null ? null : (
            <circle
              key={point.id}
              cx={x(i)}
              cy={y(point.value)}
              r={active === i ? 5.5 : 4}
              fill="var(--accent)"
              stroke="var(--surface)"
              strokeWidth={2}
            />
          ),
        )}

        {/* Direct label on the latest value only. */}
        {lastIndex >= 0 && points[lastIndex].value !== null && (
          <text
            x={x(lastIndex) + 10}
            y={y(points[lastIndex].value as number)}
            dy="0.32em"
            className="fill-ink text-xs font-semibold"
          >
            {(points[lastIndex].value as number).toFixed(1)}
          </text>
        )}
      </svg>

      {activePoint && (
        <div
          role="status"
          className="pointer-events-none absolute z-10 rounded-lg bg-surface px-3 py-2 text-xs shadow-lg ring-1 ring-border"
          style={{ left: tooltipLeft, top: PAD.top, width: TOOLTIP_WIDTH }}
        >
          <div className="flex items-center gap-2">
            <span aria-hidden="true" className="h-0.5 w-3 rounded bg-accent" />
            <span className="text-base font-semibold text-ink">
              {activePoint.value === null ? 'No score' : activePoint.value.toFixed(1)}
            </span>
          </div>
          <div className="mt-1 line-clamp-2 text-ink-2">
            #{(active ?? 0) + 1} · {activePoint.label}
          </div>
          <div className="text-ink-2">{formatDate(activePoint.date)}</div>
        </div>
      )}
    </div>
  )
}
