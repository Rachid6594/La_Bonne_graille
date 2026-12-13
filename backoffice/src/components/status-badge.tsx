import type { ReactNode } from 'react'

import { cn } from '@/lib/utils'

export type Tone = 'success' | 'pending' | 'danger' | 'neutral' | 'brand'

// Couleur = sens : vert publié, mil en attente d'une action, rouge masqué ou rejeté, gris sans suite.
const TONES: Record<Tone, string> = {
  success: 'bg-success/12 text-success',
  pending: 'bg-mil/25 text-mil-foreground',
  danger: 'bg-destructive/10 text-destructive',
  neutral: 'bg-muted text-muted-foreground',
  brand: 'bg-accent text-accent-foreground',
}

export function StatusBadge({ tone, label, className }: { tone: Tone; label: ReactNode; className?: string }) {
  return (
    <span
      className={cn(
        'inline-flex h-6 w-fit shrink-0 items-center gap-1.5 rounded-full px-2.5 text-xs font-semibold whitespace-nowrap',
        'before:size-1.5 before:rounded-full before:bg-current',
        TONES[tone],
        className,
      )}
    >
      {label}
    </span>
  )
}

// Nombre de signalements ouverts : discret à zéro, en mil s'il y a quelque chose à regarder.
export function ReportCount({ count }: { count: number }) {
  return count > 0 ? <StatusBadge tone="pending" label={count} /> : <span className="text-muted-foreground">0</span>
}
