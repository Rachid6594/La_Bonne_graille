import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useSearchParams } from 'react-router'
import { toast } from 'sonner'

import { ConfirmButton } from '@/components/confirm-button'
import { NativeSelect } from '@/components/native-select'
import { EmptyRow, PageHeader } from '@/components/page-header'
import { Pager } from '@/components/pager'
import { Rating } from '@/components/rating'
import { StatusBadge } from '@/components/status-badge'
import { Button } from '@/components/ui/button'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { api } from '@/lib/api'
import { REPORT_STATUS, REVIEW_STATUS, formatDate, formatDay } from '@/lib/labels'
import type { AdminReport, Page, ResolveAction } from '@/lib/types'

function Target({ report }: { report: AdminReport }) {
  if (report.review) {
    return (
      <div className="flex max-w-md flex-col gap-1">
        <div className="text-xs text-muted-foreground">
          Avis de {report.review.author.pseudo} sur{' '}
          {report.place ? (
            <Link to={`/lieux/${report.place.id}`} className="hover:underline">
              {report.place.name}
            </Link>
          ) : (
            'un lieu'
          )}{' '}
          <StatusBadge {...REVIEW_STATUS[report.review.status]} />
        </div>
        <Rating rating={report.review.rating} />
        <p className="text-sm">{report.review.comment || <span className="text-muted-foreground">Sans commentaire</span>}</p>
      </div>
    )
  }
  return report.place ? (
    <div>
      <div className="text-xs text-muted-foreground">Lieu</div>
      <Link to={`/lieux/${report.place.id}`} className="font-medium hover:underline">
        {report.place.name}
      </Link>
    </div>
  ) : null
}

export function ReportsPage() {
  const [params, setParams] = useSearchParams()
  const status = params.get('status') ?? 'OPEN'
  const target = params.get('target') ?? ''
  const page = Number(params.get('page') ?? 1)
  const queryClient = useQueryClient()

  const { data, isLoading } = useQuery({
    queryKey: ['reports', status, target, page],
    queryFn: () => api.get<Page<AdminReport>>('/api/admin/reports/', { status, target, page }),
    placeholderData: keepPreviousData,
  })

  const done = (message: string) => {
    toast.success(message)
    for (const key of ['reports', 'reviews', 'places', 'dashboard']) {
      void queryClient.invalidateQueries({ queryKey: [key] })
    }
  }

  const resolve = useMutation({
    mutationFn: ({ id, action }: { id: string; action: ResolveAction }) =>
      api.post(`/api/admin/reports/${id}/resolve/`, { action }),
    onSuccess: () => done('Signalement traité.'),
    onError: (error) => toast.error(error.message),
  })

  const reject = useMutation({
    mutationFn: (id: string) => api.post(`/api/admin/reports/${id}/reject/`),
    onSuccess: () => done('Signalement rejeté.'),
    onError: (error) => toast.error(error.message),
  })

  function update(changes: Record<string, string>) {
    const next = new URLSearchParams(params)
    for (const [key, value] of Object.entries(changes)) next.set(key, value)
    if (!('page' in changes)) next.delete('page')
    setParams(next)
  }

  const rows = data?.results ?? []

  return (
    <>
      <PageHeader title="Signalements" description="Traiter applique éventuellement une sanction ; rejeter ne change rien à la cible.">
        <NativeSelect value={target} onChange={(e) => update({ target: e.target.value })} aria-label="Filtrer par cible">
          <option value="">Lieux et avis</option>
          <option value="place">Lieux</option>
          <option value="review">Avis</option>
        </NativeSelect>
        <NativeSelect value={status} onChange={(e) => update({ status: e.target.value })} aria-label="Filtrer par statut">
          <option value="">Tous</option>
          {Object.entries(REPORT_STATUS).map(([value, { label }]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </NativeSelect>
      </PageHeader>

      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Motif</TableHead>
            <TableHead>Cible</TableHead>
            <TableHead>Statut</TableHead>
            <TableHead className="text-right">Actions</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.map((report) => {
            const busy = resolve.isPending || reject.isPending
            return (
              <TableRow key={report.id}>
                <TableCell className="min-w-40 whitespace-normal">
                  <div className="font-medium">{report.reason_label}</div>
                  {report.details && <p className="text-sm">{report.details}</p>}
                  <p className="mt-1 text-xs text-muted-foreground" title={formatDate(report.created_at)}>
                    Par {report.reporter.pseudo}, le {formatDay(report.created_at)}
                  </p>
                </TableCell>
                <TableCell className="min-w-72 whitespace-normal">
                  <Target report={report} />
                </TableCell>
                <TableCell>
                  <StatusBadge {...REPORT_STATUS[report.status]} />
                </TableCell>
                <TableCell>
                  {report.status === 'OPEN' && (
                    <div className="flex flex-wrap justify-end gap-1">
                      {report.review ? (
                        <ConfirmButton
                          variant="destructive"
                          disabled={busy}
                          title="Masquer cet avis ?"
                          description="L'avis ne sera plus visible et tous ses signalements ouverts seront clos. Il pourra être republié depuis la page Avis."
                          confirmLabel="Masquer l'avis"
                          onConfirm={() => resolve.mutate({ id: report.id, action: 'hide_review' })}
                        >
                          Masquer l'avis
                        </ConfirmButton>
                      ) : (
                        <ConfirmButton
                          variant="destructive"
                          disabled={busy}
                          title="Marquer ce lieu comme fermé ?"
                          description="Le lieu disparaîtra de la carte. Son statut pourra être changé depuis sa fiche."
                          confirmLabel="Marquer fermé"
                          onConfirm={() => resolve.mutate({ id: report.id, action: 'close_place' })}
                        >
                          Lieu fermé
                        </ConfirmButton>
                      )}
                      <Button size="sm" variant="outline" disabled={busy} onClick={() => resolve.mutate({ id: report.id, action: 'none' })}>
                        Traité
                      </Button>
                      <Button size="sm" variant="ghost" disabled={busy} onClick={() => reject.mutate(report.id)}>
                        Rejeter
                      </Button>
                    </div>
                  )}
                </TableCell>
              </TableRow>
            )
          })}
          {!isLoading && rows.length === 0 && <EmptyRow colSpan={4}>Aucun signalement.</EmptyRow>}
        </TableBody>
      </Table>
      <Pager page={page} data={data} onChange={(next) => update({ page: String(next) })} />
    </>
  )
}
