import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { api, setUnauthorizedHandler, tokenStore } from '../api/client'
import type { TokenResponse, User } from '../api/types'
import { AuthContext } from './context'
import type { AuthState } from './context'

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient()
  const [token, setToken] = useState<string | null>(() => tokenStore.get())

  const signOut = useCallback(() => {
    tokenStore.clear()
    setToken(null)
    queryClient.clear()
  }, [queryClient])

  useEffect(() => {
    setUnauthorizedHandler(signOut)
    return () => setUnauthorizedHandler(null)
  }, [signOut])

  const me = useQuery({
    queryKey: ['me', token],
    queryFn: () => api<User>('/api/v1/auth/me'),
    enabled: token !== null,
    retry: false,
    staleTime: Infinity,
  })

  const accept = useCallback(
    (response: TokenResponse) => {
      tokenStore.set(response.access_token)
      queryClient.setQueryData(['me', response.access_token], response.user)
      setToken(response.access_token)
    },
    [queryClient],
  )

  const signIn = useCallback(
    async (email: string, password: string) => {
      accept(
        await api<TokenResponse>('/api/v1/auth/login', {
          form: { username: email, password },
        }),
      )
    },
    [accept],
  )

  const register = useCallback(
    async (email: string, password: string, displayName: string) => {
      accept(
        await api<TokenResponse>('/api/v1/auth/register', {
          json: { email, password, display_name: displayName },
        }),
      )
    },
    [accept],
  )

  const value = useMemo<AuthState>(
    () => ({
      user: token ? (me.data ?? null) : null,
      loading: token !== null && me.isPending,
      signIn,
      register,
      signOut,
    }),
    [token, me.data, me.isPending, signIn, register, signOut],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
