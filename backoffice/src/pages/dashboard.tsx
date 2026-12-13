import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type ReactNode } from 'react'
import { Link } from 'react-router'
import { toast } from 'sonner'

import { CategoryIcon } from '@/components/category-icon'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { api } from '@/lib/api'
import { useRowLink } from '@/lib/row-link'
import { formatDay } from '@/lib/labels'
import type { AdminPlace, AdminReport, Dashboard, Page, PlaceStatus } from '@/lib/types'
import { cn } from '@/lib/utils'

const QUEUE_SIZE = 5

function plural(count: number, one: string, many: string) {
  return `${count} ${count > 1 ? many : one}`
}

// Phrase d'accueil : ce qui attend, dit simplement.
function headline(data: Dashboard): string {
  const parts = []
  if (data.places.PENDING) parts.push(plural(data.places.PENDING, 'lieu à valider', 'lieux à valider'))
  if (data.open_reports) parts.push(plural(data.open_reports, 'signalement à traiter', 'signalements à traiter'))
  return parts.length ? `${parts.join(' et ')}.` : 'Rien à traiter pour le moment.'
}

// Ligne de la file : se replie quand elle vient d'être traitée.
function QueueItem({ leaving, to, children }: { leaving: boolean; to?: string; children: ReactNode }) {
  const rowLink = useRowLink()
  const link = to ? rowLink(to) : { className: '' }
  return (
    <li
      data-leaving={leaving || undefined}
      onClick={'onClick' in link ? link.onClick : undefined}
      className={cn(
        'grid grid-rows-[1fr] border-b transition-[grid-template-rows,opacity,background-color] duration-300 last:border-b-0 data-leaving:grid-rows-[0fr] data-leaving:opacity-0 motion-reduce:transition-none',
        to && 'hover:bg-accent/40',
        link.className,
      )}
    >
      <div className="overflow-hidden">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3">{children}</div>
      </div>
    </li>
  )
}

function QueuePanel({
  title,
  count,
  to,
  empty,
  loading,
  children,
}: {
  title: string
  count: number
  to: string
  empty: string
  loading: boolean
  children: ReactNode
}) {
  return (
    <section className="overflow-hidden rounded-xl border bg-card">
      <header className="flex items-center justify-between gap-3 border-b bg-muted/50 px-4 py-3">
        <h2 className="flex items-center gap-2 text-base font-bold">
          {title}
          {count > 0 && (
            <span className="rounded-full bg-mil px-2 py-0.5 font-sans text-xs font-bold text-mil-foreground tabular-nums">{count}</span>
          )}
        </h2>
        <Link to={to} className="text-sm font-medium text-primary hover:underline">
          Tout voir
        </Link>
      </header>
      {loading ? (
        <div className="flex flex-col gap-2 p-4">
          <Skeleton className="h-10" />
          <Skeleton className="h-10" />
        </div>
      ) : count === 0 ? (
        <p className="px-4 py-6 text-sm text-muted-foreground">{empty}</p>
      ) : (
        <ul>{children}</ul>
      )}
    </section>
  )
}

function PendingPlaces({ count }: { count: number }) {
  const queryClient = useQueryClient()
  const [leaving, setLeaving] = useState<string[]>([])
  const { data, isLoading } = useQuery({
    queryKey: ['places', 'PENDING', '', 1],
    queryFn: () => api.get<Page<AdminPlace>>('/api/admin/places/', { status: 'PENDING' }),
    enabled: count > 0,
  })

  const decide = useMutation({
    mutationFn: ({ id, status }: { id: string; status: PlaceStatus }) =>
      api.post('/api/admin/places/status/', { ids: [id], status }),
    onSuccess: (_, { id, status }) => {
      toast.success(status === 'PUBLISHED' ? 'Lieu publié.' : 'Lieu rejeté.')
      setLeaving((current) => [...current, id])
      window.setTimeout(() => {
        void queryClient.invalidateQueries({ queryKey: ['places'] })
        void queryClient.invalidateQueries({ queryKey: ['dashboard'] })
      }, 320)
    },
    onError: (error) => toast.error(error.message),
  })

  return (
    <QueuePanel
      title="Lieux à valider"
      count={count}
      to="/lieux?status=PENDING"
      empty="Aucun lieu en attente. Les lieux proposés depuis l'appli arrivent ici."
      loading={count > 0 && isLoading}
    >
      {data?.results.slice(0, QUEUE_SIZE).map((place) => (
        <QueueItem key={place.id} leaving={leaving.includes(place.id)} to={`/lieux/${place.id}`}>
          {place.primary_category && (
            <CategoryIcon url={place.primary_category.icon_url} color={place.primary_category.color} className="size-9" />
          )}
          <div className="min-w-56 flex-1">
            <Link to={`/lieux/${place.id}`} className="font-semibold hover:underline">
              {place.name}
            </Link>
            <p className="text-sm text-muted-foreground">
              {[place.district, place.city].filter(Boolean).join(', ')}, proposé par {place.created_by?.pseudo ?? 'un inconnu'} le{' '}
              {formatDay(place.created_at)}
            </p>
          </div>
          <div className="flex gap-2">
            <Button size="sm" disabled={decide.isPending} onClick={() => decide.mutate({ id: place.id, status: 'PUBLISHED' })}>
              Publier
            </Button>
            <Button
              size="sm"
              variant="outline"
              disabled={decide.isPending}
              onClick={() => decide.mutate({ id: place.id, status: 'REJECTED' })}
            >
              Rejeter
            </Button>
          </div>
        </QueueItem>
      ))}
    </QueuePanel>
  )
}

function reportTarget(report: AdminReport): string {
  if (report.review) {
    return `Avis de ${report.review.author.pseudo}${report.place ? ` sur ${report.place.name}` : ''}`
  }
  return report.place ? `Lieu ${report.place.name}` : 'Cible supprimée'
}

function OpenReports({ count }: { count: number }) {
  const { data, isLoading } = useQuery({
    queryKey: ['reports', 'OPEN', '', 1],
    queryFn: () => api.get<Page<AdminReport>>('/api/admin/reports/', { status: 'OPEN' }),
    enabled: count > 0,
  })

  return (
    <QueuePanel
      title="Signalements ouverts"
      count={count}
      to="/signalements"
      empty="Aucun signalement ouvert."
      loading={count > 0 && isLoading}
    >
      {data?.results.slice(0, QUEUE_SIZE).map((report) => (
        <QueueItem key={report.id} leaving={false} to="/signalements">
          <div className="min-w-56 flex-1">
            <p className="font-semibold">{report.reason_label}</p>
            <p className="text-sm text-muted-foreground">
              {reportTarget(report)}, signalé par {report.reporter.pseudo} le {formatDay(report.created_at)}
            </p>
            {report.review?.comment && <p className="mt-1 line-clamp-2 max-w-prose text-sm">« {report.review.comment} »</p>}
          </div>
          <Button size="sm" variant="outline" nativeButton={false} render={<Link to="/signalements" />}>
            Traiter
          </Button>
        </QueueItem>
      ))}
    </QueuePanel>
  )
}

function Figure({ value, label, detail }: { value: number; label: string; detail?: string }) {
  return (
    <div className="flex items-baseline gap-3 py-3">
      <span className="w-12 font-heading text-3xl font-bold text-foreground tabular-nums">{value}</span>
      <span className="text-sm">
        {label}
        {detail && <span className="block text-xs text-muted-foreground">{detail}</span>}
      </span>
    </div>
  )
}

export function DashboardPage() {
  const { data, isLoading } = useQuery({
    queryKey: ['dashboard'],
    queryFn: () => api.get<Dashboard>('/api/admin/dashboard/'),
  })

  if (isLoading || !data) {
    return (
      <div className="flex flex-col gap-4">
        <Skeleton className="h-10 w-2/3" />
        <Skeleton className="h-48" />
        <Skeleton className="h-48" />
      </div>
    )
  }

  const calm = !data.places.PENDING && !data.open_reports

  return (
    <>
      <header className="flex flex-col gap-1">
        <h1 className={cn('text-3xl font-extrabold tracking-tight text-balance md:text-4xl', calm && 'text-success')}>{headline(data)}</h1>
        <p className="text-muted-foreground">
          {calm
            ? 'Les lieux proposés depuis l\'appli et les signalements arriveront ici.'
            : 'Publie ou rejette les lieux directement depuis cette page.'}
        </p>
      </header>

      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_17rem]">
        <div className="flex flex-col gap-6">
          <PendingPlaces count={data.places.PENDING} />
          <OpenReports count={data.open_reports} />
        </div>

        <aside className="rounded-xl border bg-card px-5 py-4">
          <h2 className="text-base font-bold">Ces 7 derniers jours</h2>
          <div className="divide-y">
            <Figure value={data.new_places_7d} label={data.new_places_7d > 1 ? 'lieux proposés' : 'lieu proposé'} />
            <Figure value={data.new_reviews_7d} label={data.new_reviews_7d > 1 ? 'avis postés' : 'avis posté'} />
            <Figure value={data.new_users_7d} label={data.new_users_7d > 1 ? 'nouveaux comptes' : 'nouveau compte'} />
          </div>
          <h2 className="mt-4 text-base font-bold">En tout</h2>
          <div className="divide-y">
            <Figure
              value={data.places.PUBLISHED}
              label={data.places.PUBLISHED > 1 ? 'lieux sur la carte' : 'lieu sur la carte'}
              detail={`${data.places.HIDDEN} masqués, ${data.places.CLOSED} fermés, ${data.places.REJECTED} rejetés`}
            />
            <Figure value={data.reviews.PUBLISHED} label="avis visibles" detail={`${data.reviews.HIDDEN} masqués`} />
            <Figure value={data.users} label={data.users > 1 ? 'comptes' : 'compte'} />
          </div>
        </aside>
      </div>
    </>
  )
}
