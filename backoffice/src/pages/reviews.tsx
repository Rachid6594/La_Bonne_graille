import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { toast } from 'sonner'

import { NativeSelect } from '@/components/native-select'
import { EmptyRow, PageHeader } from '@/components/page-header'
import { Pager } from '@/components/pager'
import { Rating } from '@/components/rating'
import { ReportCount, StatusBadge } from '@/components/status-badge'
import { Button } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
import { Input } from '@/components/ui/input'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { api } from '@/lib/api'
import { REVIEW_STATUS, formatDate, formatDay } from '@/lib/labels'
import type { AdminReview, Page } from '@/lib/types'

export function ReviewsPage() {
  const [params, setParams] = useSearchParams()
  const status = params.get('status') ?? ''
  const reported = params.get('reported') ?? ''
  const q = params.get('q') ?? ''
  const page = Number(params.get('page') ?? 1)
  const [search, setSearch] = useState(q)
  const [selected, setSelected] = useState<string[]>([])
  const queryClient = useQueryClient()

  const { data, isLoading } = useQuery({
    queryKey: ['reviews', status, reported, q, page],
    queryFn: () => api.get<Page<AdminReview>>('/api/admin/reviews/', { status, reported, q, page }),
    placeholderData: keepPreviousData,
  })

  const moderate = useMutation({
    mutationFn: (action: 'hide' | 'publish') => api.post<{ updated: number }>(`/api/admin/reviews/${action}/`, { ids: selected }),
    onSuccess: (result, action) => {
      toast.success(action === 'hide' ? `${result.updated} avis masqué(s), signalements clos.` : `${result.updated} avis republié(s).`)
      setSelected([])
      void queryClient.invalidateQueries({ queryKey: ['reviews'] })
      void queryClient.invalidateQueries({ queryKey: ['reports'] })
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
  const allChecked = rows.length > 0 && rows.every((review) => selected.includes(review.id))

  return (
    <>
      <PageHeader title="Avis" description="Les avis les plus signalés apparaissent en premier. Masquer un avis clôt ses signalements.">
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

      {selected.length > 0 && (
        <div className="flex flex-wrap items-center gap-2 rounded-lg border bg-muted/40 p-2 text-sm">
          <span className="px-2">{selected.length} sélectionné(s)</span>
          <Button size="sm" variant="destructive" onClick={() => moderate.mutate('hide')} disabled={moderate.isPending}>
            Masquer
          </Button>
          <Button size="sm" variant="outline" onClick={() => moderate.mutate('publish')} disabled={moderate.isPending}>
            Republier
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
                onCheckedChange={(checked) => setSelected(checked ? rows.map((review) => review.id) : [])}
              />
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
            <TableRow key={review.id} data-state={selected.includes(review.id) ? 'selected' : undefined}>
              <TableCell>
                <Checkbox
                  aria-label="Sélectionner cet avis"
                  checked={selected.includes(review.id)}
                  onCheckedChange={(checked) =>
                    setSelected((current) => (checked ? [...current, review.id] : current.filter((id) => id !== review.id)))
                  }
                />
              </TableCell>
              <TableCell className="min-w-64 whitespace-normal">
                <div className="flex items-center gap-2">
                  <Rating rating={review.rating} />
                  <span className="text-xs text-muted-foreground">par {review.author.pseudo}</span>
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
      <Pager page={page} data={data} onChange={(next) => update({ page: String(next) })} />
    </>
  )
}
