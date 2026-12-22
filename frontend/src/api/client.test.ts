import { afterEach, describe, expect, it, vi } from 'vitest'
import { mockApi } from '../test/render'
import { ApiError, api, setUnauthorizedHandler, tokenStore } from './client'

afterEach(() => setUnauthorizedHandler(null))

describe('api client', () => {
  it('sends the bearer token and JSON', async () => {
    tokenStore.set('tok')
    const calls = mockApi(() => ({ body: { ok: true } }))

    await api('/api/v1/debates', { json: { topic: 'x' } })

    const headers = calls[0].init.headers as Record<string, string>
    expect(calls[0].init.method).toBe('POST')
    expect(headers.Authorization).toBe('Bearer tok')
    expect(headers['Content-Type']).toBe('application/json')
    expect(calls[0].init.body).toBe('{"topic":"x"}')
  })

  it('turns FastAPI errors into readable messages', async () => {
    mockApi((url) =>
      url.endsWith('/conflict')
        ? { status: 409, body: { detail: "Can't submit a turn while the debate is 'processing_turn'." } }
        : { status: 422, body: { detail: [{ loc: ['body', 'argument'], msg: 'String should have at least 1 character' }] } },
    )

    await expect(api('/conflict')).rejects.toMatchObject({ status: 409, message: expect.stringContaining('processing_turn') })
    await expect(api('/invalid')).rejects.toMatchObject({ status: 422, message: 'String should have at least 1 character' })
  })

  it('signs out on 401 only when a token was sent', async () => {
    const onUnauthorized = vi.fn()
    setUnauthorizedHandler(onUnauthorized)
    mockApi(() => ({ status: 401, body: { detail: 'Incorrect email or password.' } }))

    // Wrong password at login: no token, so no sign-out.
    await expect(api('/api/v1/auth/login', { form: { username: 'a', password: 'b' } })).rejects.toBeInstanceOf(ApiError)
    expect(onUnauthorized).not.toHaveBeenCalled()

    tokenStore.set('expired')
    await expect(api('/api/v1/auth/me')).rejects.toMatchObject({ status: 401 })
    expect(onUnauthorized).toHaveBeenCalledOnce()
  })

  it('reports an unreachable server', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => Promise.reject(new TypeError('Failed to fetch'))))
    await expect(api('/health')).rejects.toMatchObject({ status: 0, message: 'Could not reach the ArguMind server.' })
  })
})
