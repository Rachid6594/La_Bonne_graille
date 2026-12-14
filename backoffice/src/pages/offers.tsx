import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ImageIcon, PencilIcon, PlusIcon, Trash2Icon } from 'lucide-react'
import { useMemo, useState, type FormEvent } from 'react'
import { toast } from 'sonner'

import { ConfirmButton } from '@/components/confirm-button'
import { EmptyRow, PageHeader } from '@/components/page-header'
import { StatusBadge } from '@/components/status-badge'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { NativeSelect } from '@/components/native-select'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { ApiError, api } from '@/lib/api'
import { formatDay, OFFER_STATUS } from '@/lib/labels'
import type { AdminOffer, AdminPlace, OfferStatus, Page } from '@/lib/types'

type Draft = {
  place: string
  starts_at: string
  ends_at: string
  status: OfferStatus
}

const EMPTY: Draft = {
  place: '',
  starts_at: '',
  ends_at: '',
  status: 'PUBLISHED',
}

function toInputDate(value: string) {
  return value.slice(0, 10)
}

function toApiDate(date: string, endOfDay: boolean) {
  return endOfDay ? `${date}T23:59:59` : `${date}T00:00:00`
}

function OfferDialog({
  offer,
  open,
  onClose,
}: {
  offer: AdminOffer | null
  open: boolean
  onClose: () => void
}) {
  const queryClient = useQueryClient()
  const [draft, setDraft] = useState<Draft>(
    offer
      ? {
          place: offer.place.id,
          starts_at: toInputDate(offer.starts_at),
          ends_at: toInputDate(offer.ends_at),
          status: offer.status,
        }
      : EMPTY,
  )
  const [image, setImage] = useState<File | null>(null)
  const [errors, setErrors] = useState<ApiError | null>(null)

  const { data: placesPage } = useQuery({
    queryKey: ['places-picker'],
    queryFn: () => api.get<Page<AdminPlace>>('/api/admin/places/', { status: 'PUBLISHED', page_size: 100 }),
  })
  const places = placesPage?.results ?? []

  const save = useMutation({
    mutationFn: async () => {
      if (!draft.place) throw new ApiError(400, { place: ['Choisis un lieu.'] })
      if (!draft.starts_at || !draft.ends_at) throw new ApiError(400, { starts_at: ['Indique les dates.'] })
      if (!offer && !image) throw new ApiError(400, { image: ['Ajoute une image.'] })
      const body = {
        place: draft.place,
        starts_at: toApiDate(draft.starts_at, false),
        ends_at: toApiDate(draft.ends_at, true),
        status: draft.status,
      }
      const saved = offer
        ? await api.patch<AdminOffer>(`/api/admin/offers/${offer.id}/`, body)
        : await api.post<AdminOffer>('/api/admin/offers/', body)
      if (image) await api.upload(`/api/admin/offers/${saved.id}/image/`, image)
      return saved
    },
    onSuccess: () => {
      toast.success('Bon plan enregistré.')
      void queryClient.invalidateQueries({ queryKey: ['offers'] })
      onClose()
    },
    onError: (error) => {
      if (error instanceof ApiError) setErrors(error)
      toast.error(error.message)
    },
  })

  function fieldError(name: string) {
    const message = errors?.field(name)
    return message ? <p className="text-sm text-destructive">{message}</p> : null
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    setErrors(null)
    save.mutate()
  }

  return (
    <Dialog open={open} onOpenChange={(next) => !next && onClose()}>
      <DialogContent className="max-w-lg">
        <DialogHeader>
          <DialogTitle>{offer ? 'Modifier le bon plan' : 'Nouveau bon plan'}</DialogTitle>
        </DialogHeader>
        <form id="offer-form" className="grid gap-4" onSubmit={submit}>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="offer-place">Lieu</Label>
            <NativeSelect
              id="offer-place"
              value={draft.place}
              onChange={(e) => setDraft({ ...draft, place: e.target.value })}
              required
            >
              <option value="">Choisir…</option>
              {places.map((place) => (
                <option key={place.id} value={place.id}>
                  {place.name}
                </option>
              ))}
            </NativeSelect>
            {fieldError('place')}
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="offer-start">Début</Label>
              <Input
                id="offer-start"
                type="date"
                value={draft.starts_at}
                onChange={(e) => setDraft({ ...draft, starts_at: e.target.value })}
                required
              />
              {fieldError('starts_at')}
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="offer-end">Fin</Label>
              <Input
                id="offer-end"
                type="date"
                value={draft.ends_at}
                onChange={(e) => setDraft({ ...draft, ends_at: e.target.value })}
                required
              />
              {fieldError('ends_at')}
            </div>
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="offer-status">Statut</Label>
            <NativeSelect
              id="offer-status"
              value={draft.status}
              onChange={(e) => setDraft({ ...draft, status: e.target.value as OfferStatus })}
            >
              <option value="DRAFT">Brouillon</option>
              <option value="PUBLISHED">Publié</option>
              <option value="EXPIRED">Expiré</option>
            </NativeSelect>
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="offer-image">Image {offer?.image_url ? '(remplace l\'actuelle)' : ''}</Label>
            {offer?.image_url && !image && (
              <img src={offer.image_url} alt="" className="h-28 w-full rounded-md object-cover" />
            )}
            <Input
              id="offer-image"
              type="file"
              accept="image/jpeg,image/png,image/webp"
              onChange={(e) => setImage(e.target.files?.[0] ?? null)}
            />
            {fieldError('image')}
          </div>
        </form>
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            Annuler
          </Button>
          <Button type="submit" form="offer-form" disabled={save.isPending}>
            Enregistrer
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

export function OffersPage() {
  const queryClient = useQueryClient()
  const [editing, setEditing] = useState<AdminOffer | null | undefined>(undefined)
  const { data: offers = [], isLoading } = useQuery({
    queryKey: ['offers'],
    queryFn: () => api.get<AdminOffer[]>('/api/admin/offers/'),
  })

  const remove = useMutation({
    mutationFn: (id: string) => api.delete(`/api/admin/offers/${id}/`),
    onSuccess: () => {
      toast.success('Bon plan supprimé.')
      void queryClient.invalidateQueries({ queryKey: ['offers'] })
    },
    onError: (error) => toast.error(error.message),
  })

  const sorted = useMemo(
    () => [...offers].sort((a, b) => b.starts_at.localeCompare(a.starts_at)),
    [offers],
  )

  return (
    <>
      <PageHeader
        title="Bons plans"
        description="Une promo, un plat du jour, une soirée spéciale : choisis un lieu, une image et des dates. Le bon plan s'affiche sur le site tant qu'il est en cours."
      >
        <Button type="button" onClick={() => setEditing(null)}>
          <PlusIcon /> Nouveau
        </Button>
      </PageHeader>

      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Image</TableHead>
            <TableHead>Lieu</TableHead>
            <TableHead>Période</TableHead>
            <TableHead>Statut</TableHead>
            <TableHead className="w-28" />
          </TableRow>
        </TableHeader>
        <TableBody>
          {sorted.map((offer) => (
            <TableRow key={offer.id}>
              <TableCell>
                {offer.image_url ? (
                  <img src={offer.image_url} alt="" className="size-12 rounded-md object-cover" />
                ) : (
                  <span className="flex size-12 items-center justify-center rounded-md bg-muted text-muted-foreground" title="Pas d'image">
                    <ImageIcon className="size-5" />
                  </span>
                )}
              </TableCell>
              <TableCell className="font-medium">{offer.place.name}</TableCell>
              <TableCell className="text-muted-foreground">
                {formatDay(offer.starts_at)} → {formatDay(offer.ends_at)}
              </TableCell>
              <TableCell>
                <StatusBadge {...OFFER_STATUS[offer.status]} />
              </TableCell>
              <TableCell>
                <div className="flex justify-end gap-1">
                  <Button type="button" size="sm" variant="outline" onClick={() => setEditing(offer)}>
                    <PencilIcon /> Modifier
                  </Button>
                  <ConfirmButton
                    variant="destructive"
                    title="Supprimer ce bon plan ?"
                    description="Le bon plan et son image seront supprimés définitivement."
                    confirmLabel="Supprimer"
                    onConfirm={() => remove.mutate(offer.id)}
                  >
                    <Trash2Icon /> Supprimer
                  </ConfirmButton>
                </div>
              </TableCell>
            </TableRow>
          ))}
          {!isLoading && sorted.length === 0 && (
            <EmptyRow colSpan={5}>Pas encore de bon plan. Une promo ou un plat du jour à mettre en avant ? Clique sur « Nouveau ».</EmptyRow>
          )}
        </TableBody>
      </Table>

      {editing !== undefined && (
        <OfferDialog
          key={editing?.id ?? 'new'}
          offer={editing}
          open
          onClose={() => setEditing(undefined)}
        />
      )}
    </>
  )
}
