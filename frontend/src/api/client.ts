export const API_URL: string = import.meta.env.VITE_API_URL ?? ''

const TOKEN_KEY = 'argumind.token'

// The JWT lives in localStorage: simple, and the API is a separate
// origin in production. The trade-off is that any XSS could read it,
// so the UI never renders API text as HTML (React escapes by default).
export const tokenStore = {
  get: (): string | null => localStorage.getItem(TOKEN_KEY),
  set: (token: string) => localStorage.setItem(TOKEN_KEY, token),
  clear: () => localStorage.removeItem(TOKEN_KEY),
}

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

// Set by the auth provider: called on any 401 so the app signs out.
let onUnauthorized: (() => void) | null = null

export function setUnauthorizedHandler(handler: (() => void) | null) {
  onUnauthorized = handler
}

function messageFrom(status: number, body: unknown): string {
  if (body && typeof body === 'object' && 'detail' in body) {
    const detail = (body as { detail: unknown }).detail
    if (typeof detail === 'string') return detail
    // FastAPI validation errors: [{loc, msg}, ...]
    if (Array.isArray(detail) && detail.length > 0) {
      return detail
        .map((item) => (item && typeof item === 'object' && 'msg' in item ? String(item.msg) : ''))
        .filter(Boolean)
        .join('; ')
    }
  }
  if (status >= 500) return 'The server had a problem. Please try again.'
  return `Request failed (${status}).`
}

type RequestOptions = {
  method?: string
  json?: unknown
  form?: Record<string, string>
  signal?: AbortSignal
}

export async function api<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const headers: Record<string, string> = {}
  let body: BodyInit | undefined

  const token = tokenStore.get()
  if (token) headers.Authorization = `Bearer ${token}`

  if (options.json !== undefined) {
    headers['Content-Type'] = 'application/json'
    body = JSON.stringify(options.json)
  } else if (options.form) {
    body = new URLSearchParams(options.form)
  }

  let response: Response
  try {
    response = await fetch(`${API_URL}${path}`, {
      method: options.method ?? (body ? 'POST' : 'GET'),
      headers,
      body,
      signal: options.signal,
    })
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error
    throw new ApiError(0, 'Could not reach the ArguMind server.')
  }

  if (response.status === 204) return undefined as T

  const data: unknown = await response.json().catch(() => null)

  if (!response.ok) {
    // A 401 on login is a wrong password, not an expired session.
    if (response.status === 401 && token && onUnauthorized) onUnauthorized()
    throw new ApiError(response.status, messageFrom(response.status, data))
  }

  return data as T
}
