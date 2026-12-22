import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { ScoreChart } from './ScoreChart'

const points = [
  { id: 'a', label: 'AI and jobs', date: '2026-12-01T10:00:00', value: 4 },
  { id: 'b', label: 'Nuclear power', date: '2026-12-08T10:00:00', value: null },
  { id: 'c', label: 'Social media ban', date: '2026-12-15T10:00:00', value: 6.5 },
]

describe('ScoreChart', () => {
  it('draws markers for scored debates and labels the latest value', () => {
    const { container } = render(<ScoreChart title="Reasoning score" points={points} />)

    expect(container.querySelectorAll('circle')).toHaveLength(2)
    expect(screen.getByText('6.5')).toBeInTheDocument()
    // The null breaks the line into two single-point runs: no area wash.
    expect(container.querySelectorAll('path[opacity]')).toHaveLength(0)
  })

  it('reads points with the keyboard', () => {
    render(<ScoreChart title="Reasoning score" points={points} />)
    const chart = screen.getByRole('img', { name: /Reasoning score/ })

    fireEvent.keyDown(chart, { key: 'ArrowRight' })
    expect(screen.getByRole('status')).toHaveTextContent('4.0')
    expect(screen.getByRole('status')).toHaveTextContent('AI and jobs')

    fireEvent.keyDown(chart, { key: 'ArrowRight' })
    expect(screen.getByRole('status')).toHaveTextContent('No score')

    fireEvent.keyDown(chart, { key: 'Escape' })
    expect(screen.queryByRole('status')).toBeNull()
  })
})
