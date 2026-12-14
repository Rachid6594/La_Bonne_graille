import { cn } from '@/lib/utils'

function isRasterIcon(url: string) {
  return /\.png(\?|$)/i.test(url) || (url.includes('/media/') && !/\.svg(\?|$)/i.test(url))
}

// Pastille (SVG bibliothèque) ou illustration seule (PNG personnalisé), comme sur la carte.
export function CategoryIcon({ url, color, className }: { url: string; color: string; className?: string }) {
  const bare = isRasterIcon(url)
  return (
    <span
      className={cn(
        'inline-grid size-8 shrink-0 place-items-center',
        bare ? 'bg-transparent' : 'rounded-full border-[3px] bg-white shadow-sm',
        className,
      )}
      style={bare ? undefined : { borderColor: color }}
      aria-hidden="true"
    >
      <img src={url} alt="" className={bare ? 'size-full object-contain' : 'size-[68%]'} />
    </span>
  )
}
