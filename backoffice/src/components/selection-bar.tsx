import { XIcon } from 'lucide-react'
import type { ReactNode } from 'react'

import { Button } from '@/components/ui/button'

/** Actions sur les lignes cochées. Reste en bas de l'écran pendant qu'on fait défiler le tableau. */
export function SelectionBar({ label, onClear, children }: { label: string; onClear: () => void; children: ReactNode }) {
  return (
    <div
      role="region"
      aria-label="Actions sur la sélection"
      className="sticky bottom-4 z-20 flex flex-wrap items-center gap-2 rounded-xl border bg-card p-2 pl-4 shadow-lg"
    >
      <span className="mr-2 text-sm font-semibold tabular-nums">{label}</span>
      {children}
      <Button size="sm" variant="ghost" className="ml-auto" onClick={onClear}>
        <XIcon /> Tout désélectionner
      </Button>
    </div>
  )
}
