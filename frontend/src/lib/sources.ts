export function safeUrl(source: string): string | null {
  try {
    const url = new URL(source)
    return url.protocol === 'https:' || url.protocol === 'http:' ? url.href : null
  } catch {
    return null
  }
}

export function sourceLabel(source: string): string {
  const url = safeUrl(source)
  if (!url) return source

  const parsed = new URL(url)

  // Wikipedia: show the article title.
  if (parsed.hostname.endsWith('wikipedia.org') && parsed.pathname.startsWith('/wiki/')) {
    return `Wikipedia: ${decodeURIComponent(parsed.pathname.slice(6)).replace(/_/g, ' ')}`
  }

  return parsed.hostname.replace(/^www\./, '')
}
