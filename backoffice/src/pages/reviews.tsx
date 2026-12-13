import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { toast } from 'sonner'

import { ConfirmButton } from '@/components/confirm-button'
import { NativeSelect } from '@/components/native-select'
import { EmptyRow, PageHeader } from '@/components/page-header'
import { Pager } from '@/components/pager'
import { Rating } from '@/components/rating'
import { SelectionBar } from '@/components/selection-bar'
import { ReportCount, StatusBadge } from '@/components/status-badge'
import { Button } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
import { Input } from '@/components/ui/input'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { api } from '@/lib/api'
import { REVIEW_STATUS, countLabel, formatDate, formatDay } from '@/lib/labels'
import { useRowLink } from '@/lib/row-link'
import { useSelection } from '@/lib/selection'
import type { AdminReview, Page } from '@/lib/types'

export function ReviewsPage() {
  const [params, setParams] = useSearchParams()
  const status = params.get('status') ?? ''
  const reported = params.get('reported') ?? ''
  const q = params.get('q') ?? ''
  const page = Number(params.get('page') ?? 1)
  const [search, setSearch] = useState(q)
  const queryClient = useQueryClient()
  const rowLink = useRowLink()

  const { data, isLoading } = useQuery({
    queryKey: ['reviews', status, reported, q, page],
    queryFn: () => api.get<Page<AdminReview>>('/api/admin/reviews/', { status, reported, q, page }),
    placeholderData: keepPreviousData,
  })
  const rows = data?.results ?? []
  const selection = useSelection(rows)

  function done(message: string) {
    toast.success(message)
    selection.clear()
    for (const key of ['reviews', 'review', 'reports', 'dashboard']) {
      void queryClient.invalidateQueries({ queryKey: [key] })
    }
  }

  const moderate = useMutation({
    mutationFn: (action: 'hide' | 'publish') =>
      api.post<{ updated: number }>(`/api/admin/reviews/${action}/`, { ids: selection.ids }),
    onSuccess: (result, action) =>
      done(
        action === 'hide'
          ? `${countLabel(result.updated, 'avis masqué', 'avis masqués')}, signalements clos.`
          : `${countLabel(result.updated, 'avis republié', 'avis republiés')}.`,
      ),
    onError: (error) => toast.error(error.message),
  })

  const remove = useMutation({
    mutationFn: () => api.post<{ deleted: number }>('/api/admin/reviews/delete/', { ids: selection.ids }),
    onSuccess: (result) => done(`${countLabel(result.deleted, 'avis supprimé', 'avis supprimés')}.`),
    onError: (error) => toast.error(error.message),
  })
  const busy = moderate.isPending || remove.isPending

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
      <PageHeader title="Avis" description="Les plus signalés apparaissent en premier. Ouvre un avis pour le lire en entier et le masquer, signalé ou non.">
        <form
          className="flex gap-2"
          onSubmit={(event) => {
            event.preventDefault()
            update({ q: search.trim() })
          }}
        >
          <Input placeholder="Texte, auteur, lieu" value={search} onChange={(e) => setSearch(e.target.value)} className="w-56" />
          <Button type="submit" variant="outline">
            Chercher
          </Button>
        </form>
        <NativeSelect value={reported} onChange={(e) => update({ reported: e.target.value })} aria-label="Filtrer par signalements">
          <option value="">Tous</option>
          <option value="any">Signalés</option>
          <option value="many">Très signalés</option>
        </NativeSelect>
        <NativeSelect value={status} onChange={(e) => update({ status: e.target.value })} aria-label="Filtrer par statut">
          <option value="">Tous les statuts</option>
          <option value="PUBLISHED">Publiés</option>
          <option value="HIDDEN">Masqués</option>
        </NativeSelect>
      </PageHeader>

      <Table>
        <TableHeader>
          <TableRow>
            <TableHead className="w-8">
              <Checkbox aria-label="Tout sélectionner" {...selection.all} />
            </TableHead>
            <TableHead>Avis</TableHead>
            <TableHead>Lieu</TableHead>
            <TableHead>Statut</TableHead>
            <TableHead className="hidden text-right lg:table-cell">Signalements</TableHead>
            <TableHead className="hidden xl:table-cell">Date</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.map((review) => (
            <TableRow key={review.id} data-state={selection.has(review.id) ? 'selected' : undefined} {...rowLink(`/avis/${review.id}`)}>
              <TableCell>
                <Checkbox
                  aria-label="Sélectionner cet avis"
                  checked={selection.has(review.id)}
                  onCheckedChange={(checked) => selection.toggle(review.id, checked)}
                />
              </TableCell>
              <TableCell className="min-w-64 whitespace-normal">
                <div className="flex items-center gap-2">
                  <Rating rating={review.rating} />
                  <Link to={`/avis/${review.id}`} className="text-xs text-muted-foreground hover:underline">
                    par {review.author.pseudo}
                  </Link>
                </div>
                <p className="mt-1 max-w-prose text-sm">{review.comment || <span className="text-muted-foreground">Sans commentaire</span>}</p>
                {review.photos.length > 0 && (
                  <div className="mt-1 flex gap-1">
                    {review.photos.map((photo) => (
                      <a key={photo.id} href={photo.image_url} target="_blank" rel="noreferrer">
                        <img src={photo.image_url} alt="" className="size-12 rounded object-cover" loading="lazy" />
                      </a>
                    ))}
                  </div>
                )}
              </TableCell>
              <TableCell className="whitespace-normal">
                <Link to={`/lieux/${review.place.id}`} className="font-medium hover:underline">
                  {review.place.name}
                </Link>
              </TableCell>
              <TableCell>
                <StatusBadge {...REVIEW_STATUS[review.status]} />
              </TableCell>
              <TableCell className="hidden text-right tabular-nums lg:table-cell">
                <ReportCount count={review.open_report_count} />
              </TableCell>
              <TableCell className="hidden whitespace-nowrap xl:table-cell" title={formatDate(review.created_at)}>
                {formatDay(review.created_at)}
              </TableCell>
            </TableRow>
          ))}
          {!isLoading && rows.length === 0 && <EmptyRow colSpan={6}>Aucun avis.</EmptyRow>}
        </TableBody>
      </Table>
      {selection.count > 0 && (
        <SelectionBar label={countLabel(selection.count, 'avis sélectionné', 'avis sélectionnés')} onClear={selection.clear}>
          <Button size="sm" variant="outline" disabled={busy} onClick={() => moderate.mutate('hide')}>
            Masquer
          </Button>
          <Button size="sm" variant="outline" disabled={busy} onClick={() => moderate.mutate('publish')}>
            Republier
          </Button>
          <ConfirmButton
            variant="destructive"
            disabled={busy}
            title={`Supprimer ${countLabel(selection.count, 'avis', 'avis')} ?`}
            description="Leurs photos et signalements seront supprimés définitivement. Pour retirer un avis sans le perdre, masque-le."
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
