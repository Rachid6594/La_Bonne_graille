import { cn } from '@/lib/utils'

/** Même épingle que le site public / mobile (bleu + rose + citron). */
export function LogoMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 40 40" aria-hidden="true" focusable="false" className={cn('size-9 shrink-0', className)}>
      <path d="M20 38.5s13.5-12.9 13.5-23C33.5 7.8 27.5 1.5 20 1.5S6.5 7.8 6.5 15.5c0 10.1 13.5 23 13.5 23z" fill="#2436F5" />
      <path d="M20 36.4s12-11.6 12-20.9" stroke="#1A28C9" strokeWidth="1.5" fill="none" strokeLinecap="round" opacity=".55" />
      <circle cx="20" cy="15.5" r="9" fill="#FFFFFF" />
      <path d="M13.6 15.6h12.8c0 3.8-2.9 6.6-6.4 6.6s-6.4-2.8-6.4-6.6z" fill="#FFAAC4" />
      <path d="M14.4 15.6c.6-3 2.9-5 5.6-5s5 2 5.6 5z" fill="#C8F52E" />
      <circle cx="18.2" cy="13.4" r="1" fill="#1A0B12" />
      <circle cx="21.6" cy="12.6" r=".9" fill="#FF6A1F" />
    </svg>
  )
}

export function Wordmark({ className }: { className?: string }) {
  return (
    <span className={cn('font-heading text-lg leading-none', className)}>
      Graille<span className="text-primary">Map</span>
    </span>
  )
}
