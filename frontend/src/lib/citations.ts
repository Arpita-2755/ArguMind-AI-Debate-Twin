export type Segment = { kind: 'text'; text: string } | { kind: 'cite'; number: number }

const CITATION = /\[E(\d+)\]/g

/** Split text into plain runs and [E1]-style citation markers. */
export function parseCitations(text: string): Segment[] {
  const segments: Segment[] = []
  let last = 0

  for (const match of text.matchAll(CITATION)) {
    const index = match.index ?? 0
    // "fall [E1]." -> the marker hugs the word before it, like a footnote.
    const before = text.slice(last, index).replace(/[ \t]+$/, '')
    if (before) segments.push({ kind: 'text', text: before })
    segments.push({ kind: 'cite', number: Number(match[1]) })
    last = index + match[0].length
  }

  if (last < text.length) segments.push({ kind: 'text', text: text.slice(last) })

  return segments
}

/** Models sometimes add **bold**; show the words, not the asterisks. */
export function stripMarkdown(text: string): string {
  return text.replace(/\*\*(.+?)\*\*/g, '$1')
}
