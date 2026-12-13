import { useState } from 'react'

/** Cases à cocher d'un tableau : identifiants cochés, et case « tout cocher » pour la page affichée. */
export function useSelection(rows: { id: string }[]) {
  const [selected, setSelected] = useState<string[]>([])
  const onPage = rows.filter((row) => selected.includes(row.id)).length
  return {
    ids: selected,
    count: selected.length,
    clear: () => setSelected([]),
    has: (id: string) => selected.includes(id),
    toggle: (id: string, checked: boolean) =>
      setSelected((current) => (checked ? [...current, id] : current.filter((value) => value !== id))),
    // À étaler sur la case de l'en-tête.
    all: {
      checked: rows.length > 0 && onPage === rows.length,
      indeterminate: onPage > 0 && onPage < rows.length,
      onCheckedChange: (checked: boolean) => setSelected(checked ? rows.map((row) => row.id) : []),
    },
  }
}
