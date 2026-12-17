import { ratingWord } from '@/lib/labels'
import { cn } from '@/lib/utils'

// Note GrailleMap : calebasses pleines ou vides et un mot par niveau (ratingWord).
// Même dessin que le site (backend/templates/_calebasse.html).

function Calebasse({ full }: { full: boolean }) {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true" focusable="false" className="size-4.5 shrink-0">
      {full ? (
        <>
          <path d="M9.5 2.6c-1 1.1 1 1.9 0 3.2M14.5 2.6c-1 1.1 1 1.9 0 3.2" stroke="#c9b6a2" strokeWidth="1.4" strokeLinecap="round" fill="none" />
          <path d="M4.6 11.5c.5-2.9 3.6-4.8 7.4-4.8s6.9 1.9 7.4 4.8z" fill="#FFD84A" />
          <circle cx="9.4" cy="9.6" r="1" fill="#14213D" />
          <circle cx="14.2" cy="9.1" r=".85" fill="#15803D" />
          <path d="M2.5 11.5h19c0 5-4.3 9-9.5 9s-9.5-4-9.5-9z" fill="#14213D" />
          <path d="M5 14c1.8 1.1 4.3 1.7 7 1.7s5.2-.6 7-1.7" stroke="#FF6A1F" strokeWidth="1.2" fill="none" strokeLinecap="round" />
        </>
      ) : (
        <>
          <path d="M2.5 11.5h19c0 5-4.3 9-9.5 9s-9.5-4-9.5-9z" fill="#E5E5E5" />
          <path d="M5 14c1.8 1.1 4.3 1.7 7 1.7s5.2-.6 7-1.7" stroke="#c8c8c8" strokeWidth="1.2" fill="none" strokeLinecap="round" />
        </>
      )}
    </svg>
  )
}

export function Rating({ rating, showWord = true, className }: { rating: number; showWord?: boolean; className?: string }) {
  const full = Math.min(Math.max(Math.round(rating), 0), 5)
  return (
    <span className={cn('inline-flex items-center gap-2', className)}>
      <span className="inline-flex gap-px" role="img" aria-label={`${rating} sur 5`}>
        {[0, 1, 2, 3, 4].map((index) => (
          <Calebasse key={index} full={index < full} />
        ))}
      </span>
      {showWord && <span className="text-xs font-semibold whitespace-nowrap text-accent-foreground">{ratingWord(rating)}</span>}
    </span>
  )
}
