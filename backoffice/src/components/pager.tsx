import { ChevronLeftIcon, ChevronRightIcon } from 'lucide-react'

import { Button } from '@/components/ui/button'
import type { Page } from '@/lib/types'

interface PagerProps {
  page: number
  data: Page<unknown> | undefined
  onChange: (page: number) => void
}

/** Pagination de l'API (20 éléments par page). */
export function Pager({ page, data, onChange }: PagerProps) {
  if (!data || (!data.next && !data.previous)) return null
  const pages = Math.max(1, Math.ceil(data.count / 20))
  return (
    <div className="flex items-center justify-end gap-2 text-sm text-muted-foreground">
      <span>
        Page {page} sur {pages} ({data.count} au total)
      </span>
      <Button variant="outline" size="icon" disabled={!data.previous} onClick={() => onChange(page - 1)} aria-label="Page précédente">
        <ChevronLeftIcon />
      </Button>
      <Button variant="outline" size="icon" disabled={!data.next} onClick={() => onChange(page + 1)} aria-label="Page suivante">
        <ChevronRightIcon />
      </Button>
    </div>
  )
}
