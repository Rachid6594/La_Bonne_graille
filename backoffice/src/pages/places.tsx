import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { toast } from 'sonner'

import { CategoryIcon } from '@/components/category-icon'
import { NativeSelect } from '@/components/native-select'
import { EmptyRow, PageHeader } from '@/components/page-header'
import { Pager } from '@/components/pager'
import { ReportCount, StatusBadge } from '@/components/status-badge'
import { Button } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
import { Input } from '@/components/ui/input'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { api } from '@/lib/api'
import { useRowLink } from '@/lib/row-link'
import { formatDate, formatDay, formatRating, PLACE_STATUS } from '@/lib/labels'
import type { AdminPlace, Page, PlaceStatus } from '@/lib/types'

export function PlacesPage() {
  const [params, setParams] = useSearchParams()
  const status = params.get('status') ?? ''
  const q = params.get('q') ?? ''
  const page = Number(params.get('page') ?? 1)
  const [search, setSearch] = useState(q)
  const [selected, setSelected] = useState<string[]>([])
  const queryClient = useQueryClient()
  const rowLink = useRowLink()

  const { data, isLoading } = useQuery({
    queryKey: ['places', status, q, page],
    queryFn: () => api.get<Page<AdminPlace>>('/api/admin/places/', { status, q, page }),
    placeholderData: keepPreviousData,
  })

  const setStatus = useMutation({
    mutationFn: (next: PlaceStatus) => api.post<{ updated: number }>('/api/admin/places/status/', { ids: selected, status: next }),
    onSuccess: (result, next) => {
      toast.success(`${result.updated} lieu(x) passé(s) en « ${PLACE_STATUS[next].label} ».`)
      setSelected([])
      void queryClient.invalidateQueries({ queryKey: ['places'] })
      void queryClient.invalidateQueries({ queryKey: ['dashboard'] })
    },
    onError: (error) => toast.error(error.message),
  })

  function update(changes: Record<string, string>) {
    const next = new URLSearchParams(params)
    for (const [key, value] of Object.entries(changes)) {
      if (value) next.set(key, value)
      else next.delete(key)
    }
    if (!('page' in changes)) next.delete('page')
    setParams(next)
    setSelected([])
  }

  const rows = data?.results ?? []
  const allChecked = rows.length > 0 && rows.every((place) => selected.includes(place.id))

  return (
    <>
      <PageHeader title="Lieux" description="Les lieux proposés depuis l'appli arrivent en attente : publie-les ou rejette-les.">
        <form
          className="flex gap-2"
          onSubmit={(event) => {
            event.preventDefault()
            update({ q: search.trim() })
          }}
        >
          <Input placeholder="Nom, quartier, auteur" value={search} onChange={(e) => setSearch(e.target.value)} className="w-56" />
          <Button type="submit" variant="outline">
            Chercher
          </Button>
        </form>
        <NativeSelect value={status} onChange={(e) => update({ status: e.target.value })} aria-label="Filtrer par statut">
          <option value="">Tous les statuts</option>
          {Object.entries(PLACE_STATUS).map(([value, { label }]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </NativeSelect>
      </PageHeader>

      {selected.length > 0 && (
        <div className="flex flex-wrap items-center gap-2 rounded-lg border bg-muted/40 p-2 text-sm">
          <span className="px-2">{selected.length} sélectionné(s)</span>
          <Button size="sm" onClick={() => setStatus.mutate('PUBLISHED')} disabled={setStatus.isPending}>
            Publier
          </Button>
          <Button size="sm" variant="destructive" onClick={() => setStatus.mutate('REJECTED')} disabled={setStatus.isPending}>
            Rejeter
          </Button>
          <Button size="sm" variant="outline" onClick={() => setStatus.mutate('CLOSED')} disabled={setStatus.isPending}>
            Marquer fermé
          </Button>
        </div>
      )}

      <Table>
        <TableHeader>
          <TableRow>
            <TableHead className="w-8">
              <Checkbox
                aria-label="Tout sélectionner"
                checked={allChecked}
                onCheckedChange={(checked) => setSelected(checked ? rows.map((place) => place.id) : [])}
              />
            </TableHead>
            <TableHead>Lieu</TableHead>
            <TableHead>
              <span className="sr-only sm:not-sr-only">Catégorie</span>
            </TableHead>
            <TableHead className="hidden sm:table-cell">Statut</TableHead>
            <TableHead className="text-right">Avis</TableHead>
            <TableHead className="hidden text-right lg:table-cell">Signalements</TableHead>
            <TableHead className="hidden xl:table-cell">Proposé par</TableHead>
            <TableHead className="hidden xl:table-cell">Ajouté le</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.map((place) => (
            <TableRow key={place.id} data-state={selected.includes(place.id) ? 'selected' : undefined} {...rowLink(`/lieux/${place.id}`)}>
              <TableCell>
                <Checkbox
                  aria-label={`Sélectionner ${place.name}`}
                  checked={selected.includes(place.id)}
                  onCheckedChange={(checked) =>
                    setSelected((current) => (checked ? [...current, place.id] : current.filter((id) => id !== place.id)))
                  }
                />
              </TableCell>
              <TableCell>
                <Link to={`/lieux/${place.id}`} className="font-medium hover:underline">
                  {place.name}
                </Link>
                <div className="text-xs text-muted-foreground">{[place.district, place.city].filter(Boolean).join(', ')}</div>
                <StatusBadge {...PLACE_STATUS[place.status]} className="mt-1 sm:hidden" />
              </TableCell>
              <TableCell>
                {place.primary_category ? (
                  <span className="flex items-center gap-2">
                    <CategoryIcon url={place.primary_category.icon_url} color={place.primary_category.color} className="size-6 border-2" />
                    <span className="hidden sm:inline">{place.primary_category.name}</span>
                  </span>
                ) : (
                  'Aucune'
                )}
              </TableCell>
              <TableCell className="hidden sm:table-cell">
                <StatusBadge {...PLACE_STATUS[place.status]} />
              </TableCell>
              <TableCell className="text-right tabular-nums">
                {place.review_count ? `${formatRating(place.average_rating)} (${place.review_count})` : '0'}
              </TableCell>
              <TableCell className="hidden text-right tabular-nums lg:table-cell">
                <ReportCount count={place.open_report_count} />
              </TableCell>
              <TableCell className="hidden xl:table-cell">{place.created_by?.pseudo ?? 'Aucun'}</TableCell>
              <TableCell className="hidden whitespace-nowrap xl:table-cell" title={formatDate(place.created_at)}>
                {formatDay(place.created_at)}
              </TableCell>
            </TableRow>
          ))}
          {!isLoading && rows.length === 0 && <EmptyRow colSpan={8}>Aucun lieu.</EmptyRow>}
        </TableBody>
      </Table>
      <Pager page={page} data={data} onChange={(next) => update({ page: String(next) })} />
    </>
  )
}
