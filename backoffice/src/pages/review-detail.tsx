import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowLeftIcon } from 'lucide-react'
import { Link, useParams } from 'react-router'
import { toast } from 'sonner'

import { ModerationBar } from '@/components/moderation-bar'
import { PageHeader } from '@/components/page-header'
import { Rating } from '@/components/rating'
import { StatusBadge } from '@/components/status-badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { api } from '@/lib/api'
import { REPORT_STATUS, REVIEW_STATUS, formatDate, formatDay } from '@/lib/labels'
import type { AdminReviewDetail } from '@/lib/types'

export function ReviewDetailPage() {
  const { id = '' } = useParams()
  const queryClient = useQueryClient()
  const { data: review } = useQuery({
    queryKey: ['review', id],
    queryFn: () => api.get<AdminReviewDetail>(`/api/admin/reviews/${id}/`),
  })

  const moderate = useMutation({
    mutationFn: (action: 'hide' | 'publish') => api.post(`/api/admin/reviews/${action}/`, { ids: [id] }),
    onSuccess: (_, action) => {
      toast.success(action === 'hide' ? 'Avis masqué.' : 'Avis republié.')
      for (const key of ['review', 'reviews', 'reports', 'dashboard']) {
        void queryClient.invalidateQueries({ queryKey: [key] })
      }
    },
    onError: (error) => toast.error(error.message),
  })

  if (!review) return <Skeleton className="h-96" />

  const openReports = review.reports.filter((report) => report.status === 'OPEN').length
  const hidden = review.status === 'HIDDEN'

  return (
    <>
      <Link to="/avis" className="flex items-center gap-1 text-sm text-muted-foreground hover:underline">
        <ArrowLeftIcon className="size-4" /> Avis
      </Link>
      <PageHeader title={`Avis de ${review.author.pseudo}`} description={`Posté le ${formatDate(review.created_at)}`}>
        <Button variant="outline" size="sm" nativeButton={false} render={<Link to={`/lieux/${review.place.id}`} />}>
          Fiche du lieu
        </Button>
      </PageHeader>

      <ModerationBar
        status={REVIEW_STATUS[review.status]}
        actions={
          hidden ? (
            <Button size="sm" disabled={moderate.isPending} onClick={() => moderate.mutate('publish')}>
              Republier
            </Button>
          ) : (
            <Button size="sm" variant="outline" disabled={moderate.isPending} onClick={() => moderate.mutate('hide')}>
              Masquer
            </Button>
          )
        }
      >
        {hidden
          ? "N'apparaît plus sous le lieu. Son auteur le voit encore dans ses avis."
          : openReports > 0
            ? `Visible sous le lieu. Le masquer clôt aussi ${openReports > 1 ? `ses ${openReports} signalements ouverts` : 'son signalement ouvert'}.`
            : "Visible sous le lieu, sur le site et dans l'appli."}
      </ModerationBar>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>
              Sur{' '}
              <Link to={`/lieux/${review.place.id}`} className="hover:underline">
                {review.place.name}
              </Link>
            </CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            <Rating rating={review.rating} className="[&_svg]:size-6" />
            {review.comment ? (
              <p className="max-w-prose whitespace-pre-line">{review.comment}</p>
            ) : (
              <p className="text-muted-foreground">Note sans commentaire.</p>
            )}
            {review.photos.length > 0 && (
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                {review.photos.map((photo) => (
                  <a key={photo.id} href={photo.image_url} target="_blank" rel="noreferrer" className="overflow-hidden rounded-lg border">
                    <img src={photo.image_url} alt="" className="aspect-[4/3] w-full object-cover" loading="lazy" />
                  </a>
                ))}
              </div>
            )}
            {Date.parse(review.updated_at) - Date.parse(review.created_at) > 60_000 && (
              <p className="text-xs text-muted-foreground">Modifié le {formatDate(review.updated_at)}</p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Signalements ({review.reports.length})</CardTitle>
          </CardHeader>
          <CardContent>
            {review.reports.length === 0 ? (
              <p className="text-sm text-muted-foreground">Personne n'a signalé cet avis.</p>
            ) : (
              <ul className="flex flex-col divide-y">
                {review.reports.map((report) => (
                  <li key={report.id} className="flex flex-col gap-1 py-3 first:pt-0 last:pb-0">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-medium">{report.reason_label}</span>
                      <StatusBadge {...REPORT_STATUS[report.status]} />
                    </div>
                    {report.details && <p className="text-sm">{report.details}</p>}
                    <p className="text-xs text-muted-foreground" title={formatDate(report.created_at)}>
                      Par {report.reporter.pseudo}, le {formatDay(report.created_at)}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      </div>
    </>
  )
}
