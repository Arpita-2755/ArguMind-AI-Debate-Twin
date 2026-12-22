import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import { ApiError } from '../api/client'
import { useAuth } from '../auth/useAuth'
import { ThemeToggle } from '../components/Layout'
import { Button, ErrorBanner, TextField } from '../components/ui'

export function AuthPage({ mode }: { mode: 'login' | 'register' }) {
  const { user, signIn, register } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const from = (location.state as { from?: string } | null)?.from ?? '/'

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [displayName, setDisplayName] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  if (user) return <Navigate to={from} replace />

  const isRegister = mode === 'register'

  async function onSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    setBusy(true)
    try {
      if (isRegister) await register(email, password, displayName)
      else await signIn(email, password)
      navigate(from, { replace: true })
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Something went wrong.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="flex min-h-dvh flex-col items-center justify-center px-4">
      <div className="absolute top-4 right-4">
        <ThemeToggle />
      </div>
      <div className="w-full max-w-sm">
        <h1 className="text-2xl font-semibold text-ink">ArguMind</h1>
        <p className="mt-1 text-sm text-ink-2">
          Debate an AI that checks your facts, argues from evidence, and learns how you reason.
        </p>

        <form onSubmit={onSubmit} className="mt-8 space-y-4 rounded-xl bg-surface p-6 ring-1 ring-border">
          <h2 className="text-lg font-semibold text-ink">{isRegister ? 'Create an account' : 'Sign in'}</h2>

          {isRegister && (
            <TextField
              label="Name"
              autoComplete="name"
              required
              maxLength={100}
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
            />
          )}
          <TextField
            label="Email"
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
          <TextField
            label="Password"
            type="password"
            autoComplete={isRegister ? 'new-password' : 'current-password'}
            required
            minLength={isRegister ? 8 : undefined}
            maxLength={128}
            hint={isRegister ? 'At least 8 characters.' : undefined}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />

          {error && <ErrorBanner>{error}</ErrorBanner>}

          <Button type="submit" busy={busy} className="w-full">
            {isRegister ? 'Create account' : 'Sign in'}
          </Button>

          <p className="text-center text-sm text-ink-2">
            {isRegister ? 'Already have an account? ' : 'New here? '}
            <Link
              to={isRegister ? '/login' : '/register'}
              state={location.state}
              className="text-link underline-offset-2 hover:underline"
            >
              {isRegister ? 'Sign in' : 'Create an account'}
            </Link>
          </p>
        </form>
      </div>
    </div>
  )
}
