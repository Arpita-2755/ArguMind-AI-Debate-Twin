import { Link } from 'react-router-dom'
import { EmptyState } from '../components/ui'

export function NotFoundPage() {
  return (
    <EmptyState title="Page not found">
      <Link to="/" className="text-link underline-offset-2 hover:underline">
        Back to your debates
      </Link>
    </EmptyState>
  )
}
