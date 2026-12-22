export function winnerLabel(winner: string | null | undefined): string | null {
  if (!winner) return null
  return winner.toLowerCase() === 'user' ? 'You won' : 'Opponent won'
}
