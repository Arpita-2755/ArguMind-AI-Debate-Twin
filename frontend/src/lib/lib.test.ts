import { describe, expect, it } from 'vitest'
import { parseCitations, stripMarkdown } from './citations'
import { winnerLabel } from './format'
import { safeUrl, sourceLabel } from './sources'

describe('parseCitations', () => {
  it('splits text and [E#] markers in order', () => {
    expect(parseCitations('Demand rose [E1][E3]. See [E12]')).toEqual([
      { kind: 'text', text: 'Demand rose' },
      { kind: 'cite', number: 1 },
      { kind: 'cite', number: 3 },
      { kind: 'text', text: '. See' },
      { kind: 'cite', number: 12 },
    ])
  })

  it('leaves text without markers alone', () => {
    expect(parseCitations('No sources. [Note] [E] [e1]')).toEqual([
      { kind: 'text', text: 'No sources. [Note] [E] [e1]' },
    ])
    expect(parseCitations('')).toEqual([])
  })

  it('strips markdown bold only', () => {
    expect(stripMarkdown('A **strong** claim, 2*3*4')).toBe('A strong claim, 2*3*4')
  })
})

describe('sources', () => {
  it('only accepts http(s) URLs', () => {
    expect(safeUrl('https://example.org/a')).toBe('https://example.org/a')
    expect(safeUrl('http://example.org')).toBe('http://example.org/')
    expect(safeUrl('javascript:alert(1)')).toBeNull()
    expect(safeUrl('data:text/html,<script>')).toBeNull()
    expect(safeUrl('jevons.md')).toBeNull()
  })

  it('labels Wikipedia articles and hosts', () => {
    expect(sourceLabel('https://en.wikipedia.org/wiki/Devin_%28AI%29')).toBe('Wikipedia: Devin (AI)')
    expect(sourceLabel('https://www.bls.gov/ooh/x.htm')).toBe('bls.gov')
    expect(sourceLabel('jevons.md')).toBe('jevons.md')
  })
})

describe('winnerLabel', () => {
  it('speaks to the user', () => {
    expect(winnerLabel('User')).toBe('You won')
    expect(winnerLabel('Opponent')).toBe('Opponent won')
    expect(winnerLabel(null)).toBeNull()
  })
})
