// Readable names for the generated API types (src/api/schema.d.ts).
// Regenerate after backend changes:
//   python -m scripts.export_openapi   (repo root)
//   npm run gen:api                    (frontend/)
import type { components } from './schema'

type Schemas = components['schemas']

export type User = Schemas['UserOut']
export type TokenResponse = Schemas['TokenResponse']
export type DebateSummary = Schemas['DebateSummary']
export type DebateDetail = Schemas['DebateDetail']
export type DebateList = Schemas['DebateList']
export type DebateStatus = Schemas['DebateStatus']
export type CreateDebateRequest = Schemas['CreateDebateRequest']
export type DebateOptions = Schemas['DebateOptions']
export type RoundOut = Schemas['RoundOut']
export type ToolUse = Schemas['ToolUse']
export type FactCheckReport = Schemas['FactCheckReport']
export type ClaimCheck = Schemas['ClaimCheck']
export type Verdict = Schemas['Verdict']
export type DebateResult = Schemas['DebateResult']
export type JudgeResult = Schemas['JudgeResult']
export type ProfileOut = Schemas['ProfileOut']
export type HistoryPoint = Schemas['HistoryPoint']
export type ReasoningMemory = Schemas['ReasoningMemory']
export type MemoryType = Schemas['MemoryType']
export type MemoriesOut = Schemas['MemoriesOut']
export type UserReasoningProfile = Schemas['UserReasoningProfile']

export const RUNNING_STATUSES: readonly DebateStatus[] = [
  'preparing',
  'processing_turn',
  'finishing',
]

export function isRunning(status: DebateStatus): boolean {
  return RUNNING_STATUSES.includes(status)
}
