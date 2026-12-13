import { cn } from '@/lib/utils'

// Pastille d'une catégorie : même dessin que sur la carte (fond blanc, anneau de couleur, icône SVG).
export function CategoryIcon({ url, color, className }: { url: string; color: string; className?: string }) {
  return (
    <span
      className={cn('inline-grid size-8 shrink-0 place-items-center rounded-full border-[3px] bg-white shadow-sm', className)}
      style={{ borderColor: color }}
      aria-hidden="true"
    >
      <img src={url} alt="" className="size-[68%]" />
    </span>
  )
}
