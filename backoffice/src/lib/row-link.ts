import type { MouseEvent } from 'react'
import { useNavigate } from 'react-router'

// Ligne de tableau cliquable en entier. Les liens, boutons et cases à cocher gardent leur propre clic,
// et le nom reste un vrai lien pour le clavier. Ctrl ou Cmd + clic ouvre dans un nouvel onglet.
const INTERACTIVE = 'a, button, input, label, select, textarea, [role="checkbox"], [role="button"]'

export function useRowLink() {
  const navigate = useNavigate()
  return (to: string) => ({
    className: 'cursor-pointer',
    onClick: (event: MouseEvent<HTMLElement>) => {
      if ((event.target as HTMLElement).closest(INTERACTIVE)) return
      if (window.getSelection()?.toString()) return // l'utilisateur sélectionne du texte
      if (event.metaKey || event.ctrlKey) {
        window.open(`${import.meta.env.BASE_URL.replace(/\/$/, '')}${to}`, '_blank', 'noopener')
        return
      }
      navigate(to)
    },
  })
}
