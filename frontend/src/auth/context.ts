import { createContext } from 'react'
import type { User } from '../api/types'

export type AuthState = {
  user: User | null
  // True while a stored token is being checked on first load.
  loading: boolean
  signIn: (email: string, password: string) => Promise<void>
  register: (email: string, password: string, displayName: string) => Promise<void>
  signOut: () => void
}

export const AuthContext = createContext<AuthState | null>(null)
