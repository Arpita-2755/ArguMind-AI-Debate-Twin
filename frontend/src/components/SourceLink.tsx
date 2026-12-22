import { safeUrl, sourceLabel } from '../lib/sources'

/** A source from the API: a link only when it is an http(s) URL. */
export function SourceLink({ source }: { source: string }) {
  const url = safeUrl(source)

  if (!url) return <span className="text-ink-2">{source}</span>

  return (
    <a
      href={url}
      target="_blank"
      rel="noopener noreferrer"
      className="text-link underline-offset-2 hover:underline"
      title={url}
    >
      {sourceLabel(source)}
    </a>
  )
}
