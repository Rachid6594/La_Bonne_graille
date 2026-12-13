import type { ReactNode } from 'react'

import { StatusBadge, type Tone } from '@/components/status-badge'
import { cn } from '@/lib/utils'

// Même code couleur que les badges : mil quand une décision est attendue.
const SURFACES: Record<Tone, string> = {
  pending: 'border-mil/60 bg-mil/12',
  success: 'border-success/25 bg-success/6',
  danger: 'border-destructive/25 bg-destructive/5',
  neutral: 'bg-muted/60',
  brand: 'bg-accent/50',
}

/** En tête d'une fiche : le statut, ce qu'il veut dire pour les utilisateurs, et les décisions possibles. */
export function ModerationBar({
  status,
  children,
  actions,
}: {
  status: { label: string; tone: Tone }
  children: ReactNode
  actions?: ReactNode
}) {
  return (
    <section
      aria-label="Modération"
      className={cn('flex flex-wrap items-center gap-x-4 gap-y-3 rounded-xl border px-4 py-3', SURFACES[status.tone])}
    >
      <StatusBadge {...status} />
      <p className="min-w-56 flex-1 text-sm">{children}</p>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </section>
  )
}
