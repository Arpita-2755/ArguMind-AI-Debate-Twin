import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { tokenStore } from '../api/client'
import { user } from '../test/fixtures'
import { mockApi, renderAt } from '../test/render'
import { AuthPage } from './AuthPage'

const routes = [
  { path: '/login', element: <AuthPage mode="login" /> },
  { path: '/', element: <p>Home page</p> },
]

describe('AuthPage', () => {
  it('signs in with the OAuth2 form and stores the token', async () => {
    const calls = mockApi((url) =>
      url.endsWith('/auth/login')
        ? { body: { access_token: 'new-token', token_type: 'bearer', expires_in: 7200, user } }
        : url.endsWith('/auth/me')
          ? { body: user }
          : undefined,
    )

    renderAt('/login', routes)

    await userEvent.type(screen.getByLabelText('Email'), 'ada@example.test')
    await userEvent.type(screen.getByLabelText('Password'), 'correct horse')
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }))

    expect(await screen.findByText('Home page')).toBeInTheDocument()
    expect(tokenStore.get()).toBe('new-token')

    const body = calls[0].init.body as URLSearchParams
    expect(body.get('username')).toBe('ada@example.test')
    expect(body.get('password')).toBe('correct horse')
  })

  it('shows the server message on a wrong password', async () => {
    mockApi(() => ({ status: 401, body: { detail: 'Incorrect email or password.' } }))

    renderAt('/login', routes)

    await userEvent.type(screen.getByLabelText('Email'), 'ada@example.test')
    await userEvent.type(screen.getByLabelText('Password'), 'wrong')
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Incorrect email or password.')
    expect(tokenStore.get()).toBeNull()
  })
})
