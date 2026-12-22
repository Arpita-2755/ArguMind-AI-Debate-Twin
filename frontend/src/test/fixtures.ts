import type { DebateDetail, User } from '../api/types'

export const user: User = {
  id: 'u1',
  email: 'ada@example.test',
  display_name: 'Ada',
  created_at: '2026-12-22T10:00:00',
}

const base = {
  id: 'd1',
  topic: 'Should AI replace software engineers?',
  user_stance: 'Support',
  ai_stance: 'Oppose',
  error: null,
  stage: null,
  winner: null,
  created_at: '2026-12-22T10:00:00',
  updated_at: '2026-12-22T10:05:00',
  plan: {
    topic: 'Should AI replace software engineers?',
    category: 'Technology',
    difficulty: 'Advanced',
    strategy: 'Stress accountability and evidence.',
    ai_position: 'Oppose',
    rounds: 2,
    opening_speaker: 'User',
  },
  result: null,
} satisfies Partial<DebateDetail>

export const roundOne: DebateDetail['rounds'][number] = {
  round_number: 1,
  phase: 'opening',
  user_argument: 'Copilot writes 95 percent of code.',
  opponent_argument:
    'That figure is **not** supported [E1]. Even so, demand rose [E2][E9].\n\nSecond paragraph.',
  fact_check: {
    checks: [
      {
        claim: 'Copilot writes 95 percent of code',
        verdict: 'misleading',
        explanation: 'GitHub reports much lower shares.',
        sources: ['https://github.blog/research', 'javascript:alert(1)'],
      },
    ],
    summary: '',
  },
  evidence_sources: ['https://en.wikipedia.org/wiki/Jevons_paradox', 'jevons.md'],
  tools_used: [
    {
      agent: 'FactChecker',
      tool_name: 'web_search',
      arguments: { query: 'copilot share of code' },
      ok: true,
      duration_ms: 4100,
      result_preview: '...',
    },
  ],
}

export const awaitingRoundTwo: DebateDetail = {
  ...base,
  status: 'awaiting_argument',
  current_round: 2,
  total_rounds: 2,
  rounds: [roundOne],
  can_submit_turn: true,
  can_finish: true,
}

export const processingTurn: DebateDetail = {
  ...awaitingRoundTwo,
  status: 'processing_turn',
  stage: 'Retrieving evidence',
  can_submit_turn: false,
  can_finish: false,
}

export const completed: DebateDetail = {
  ...awaitingRoundTwo,
  status: 'completed',
  winner: 'Opponent',
  can_submit_turn: false,
  can_finish: false,
  result: {
    judge: {
      winner: 'Opponent',
      logic_score: 8,
      evidence_score: 7.5,
      clarity_score: 7,
      persuasion_score: 8,
      strengths: ['Clear structure'],
      weaknesses: ['Unsourced statistics'],
      summary: 'The opponent dismantled the statistics.',
    },
    reflection: {
      reasoning_patterns: ['Causal reasoning'],
      strengths: [],
      weaknesses: [],
      assumptions: ['Automation is linear'],
      fallacies: [],
      evidence_usage: 'light',
      overall_reasoning_quality: 5,
      summary: 'Relied on a single statistic.',
    },
    fingerprint: {
      reasoning_style: ['quantitative'],
      strongest_reasoning_patterns: [],
      weakest_reasoning_patterns: [],
      evidence_style: 'single statistics',
      argument_style: [],
      common_assumptions: [],
      fallacy_tendencies: [],
      reasoning_strengths: [],
      reasoning_weaknesses: [],
      overall_reasoning_score: 4,
      profile_summary: '',
    },
    memories_updated: 17,
  },
}
