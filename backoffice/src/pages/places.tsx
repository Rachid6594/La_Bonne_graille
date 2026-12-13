import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { toast } from 'sonner'

import { CategoryIcon } from '@/components/category-icon'
import { ConfirmButton } from '@/components/confirm-button'
import { NativeSelect } from '@/components/native-select'
import { EmptyRow, PageHeader } from '@/components/page-header'
import { Pager } from '@/components/pager'
import { SelectionBar } from '@/components/selection-bar'
import { ReportCount, StatusBadge } from '@/components/status-badge'
import { Button } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
import { Input } from '@/components/ui/input'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { api } from '@/lib/api'
import { countLabel, formatDate, formatDay, formatRating, PLACE_STATUS } from '@/lib/labels'
import { useRowLink } from '@/lib/row-link'
import { useSelection } from '@/lib/selection'
import type { AdminPlace, Page, PlaceStatus } from '@/lib/types'

export function PlacesPage() {
  const [params, setParams] = useSearchParams()
  const status = params.get('status') ?? ''
  const q = params.get('q') ?? ''
  const page = Number(params.get('page') ?? 1)
  const [search, setSearch] = useState(q)
  const queryClient = useQueryClient()
  const rowLink = useRowLink()

  const { data, isLoading } = useQuery({
    queryKey: ['places', status, q, page],
    queryFn: () => api.get<Page<AdminPlace>>('/api/admin/places/', { status, q, page }),
    placeholderData: keepPreviousData,
  })
  const rows = data?.results ?? []
  const selection = useSelection(rows)

  function done(message: string) {
    toast.success(message)
    selection.clear()
    for (const key of ['places', 'place', 'dashboard']) {
      void queryClient.invalidateQueries({ queryKey: [key] })
    }
  }

  const setStatus = useMutation({
    mutationFn: (next: PlaceStatus) =>
      api.post<{ updated: number }>('/api/admin/places/status/', { ids: selection.ids, status: next }),
    onSuccess: (result, next) =>
      done(`${countLabel(result.updated, 'lieu passé', 'lieux passés')} en « ${PLACE_STATUS[next].label} ».`),
    onError: (error) => toast.error(error.message),
  })

  const remove = useMutation({
    mutationFn: () => api.post<{ deleted: number }>('/api/admin/places/delete/', { ids: selection.ids }),
    onSuccess: (result) => done(`${countLabel(result.deleted, 'lieu supprimé', 'lieux supprimés')}.`),
    onError: (error) => toast.error(error.message),
  })
  const busy = setStatus.isPending || remove.isPending

  function update(changes: Record<string, string>) {
    const next = new URLSearchParams(params)
    for (const [key, value] of Object.entries(changes)) {
      if (value) next.set(key, value)
      else next.delete(key)
    }
    if (!('page' in changes)) next.delete('page')
    setParams(next)
    selection.clear()
  }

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

      <Table>
        <TableHeader>
          <TableRow>
            <TableHead className="w-8">
              <Checkbox aria-label="Tout sélectionner" {...selection.all} />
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
            <TableRow key={place.id} data-state={selection.has(place.id) ? 'selected' : undefined} {...rowLink(`/lieux/${place.id}`)}>
              <TableCell>
                <Checkbox
                  aria-label={`Sélectionner ${place.name}`}
                  checked={selection.has(place.id)}
                  onCheckedChange={(checked) => selection.toggle(place.id, checked)}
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
      {selection.count > 0 && (
        <SelectionBar label={countLabel(selection.count, 'lieu sélectionné', 'lieux sélectionnés')} onClear={selection.clear}>
          <Button size="sm" disabled={busy} onClick={() => setStatus.mutate('PUBLISHED')}>
            Publier
          </Button>
          <Button size="sm" variant="outline" disabled={busy} onClick={() => setStatus.mutate('HIDDEN')}>
            Masquer
          </Button>
          <Button size="sm" variant="outline" disabled={busy} onClick={() => setStatus.mutate('REJECTED')}>
            Rejeter
          </Button>
          <Button size="sm" variant="outline" disabled={busy} onClick={() => setStatus.mutate('CLOSED')}>
            Marquer fermé
          </Button>
          <ConfirmButton
            variant="destructive"
            disabled={busy}
            title={`Supprimer ${countLabel(selection.count, 'lieu', 'lieux')} ?`}
            description="Leurs photos, avis et signalements seront supprimés définitivement. Pour retirer un lieu de la carte sans rien perdre, masque-le."
            confirmLabel="Supprimer définitivement"
            onConfirm={() => remove.mutate()}
          >
            Supprimer
          </ConfirmButton>
        </SelectionBar>
      )}
      <Pager page={page} data={data} onChange={(next) => update({ page: String(next) })} />
    </>
  )
}
