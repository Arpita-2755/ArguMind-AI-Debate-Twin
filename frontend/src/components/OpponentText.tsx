import { Fragment } from 'react'
import { parseCitations, stripMarkdown } from '../lib/citations'
import { safeUrl, sourceLabel } from '../lib/sources'

function Citation({ number, sources }: { number: number; sources: string[] }) {
  const source = sources[number - 1]
  const url = source ? safeUrl(source) : null
  const label = `Evidence ${number}${source ? `: ${sourceLabel(source)}` : ''}`

  const marker = (
    <sup className="ml-0.5 rounded bg-surface-2 px-1 text-[11px] font-semibold text-link">
      E{number}
    </sup>
  )

  if (!url) return <span title={label}>{marker}</span>

  return (
    <a href={url} target="_blank" rel="noopener noreferrer" aria-label={label} title={label}>
      {marker}
    </a>
  )
}

/**
 * The Opponent's reply: paragraphs, with [E1] markers turned into
 * numbered links to the evidence shown in that round (E1 = first
 * source). Rendered as React text, never as HTML.
 */
export function OpponentText({ text, sources }: { text: string; sources: string[] }) {
  const paragraphs = stripMarkdown(text)
    .split(/\n\s*\n/)
    .map((p) => p.trim())
    .filter(Boolean)

  return (
    <div className="space-y-3 leading-relaxed">
      {paragraphs.map((paragraph, i) => (
        <p key={i}>
          {parseCitations(paragraph).map((segment, j) =>
            segment.kind === 'text' ? (
              <Fragment key={j}>{segment.text}</Fragment>
            ) : (
              <Citation key={j} number={segment.number} sources={sources} />
            ),
          )}
        </p>
      ))}
    </div>
  )
}
