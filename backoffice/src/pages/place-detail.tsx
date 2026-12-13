import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowLeftIcon, ExternalLinkIcon, Trash2Icon } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { toast } from 'sonner'

import { ConfirmButton } from '@/components/confirm-button'
import { CategoryIcon } from '@/components/category-icon'
import { ModerationBar } from '@/components/moderation-bar'
import { NativeSelect } from '@/components/native-select'
import { PageHeader } from '@/components/page-header'
import { StatusBadge } from '@/components/status-badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Checkbox } from '@/components/ui/checkbox'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Skeleton } from '@/components/ui/skeleton'
import { Textarea } from '@/components/ui/textarea'
import { ApiError, api } from '@/lib/api'
import { PLACE_STATUS, formatDate } from '@/lib/labels'
import type { AdminCategory, AdminPlace, PlaceStatus } from '@/lib/types'

type Form = {
  name: string
  description: string
  address: string
  district: string
  city: string
  phone: string
  opening_hours: string
  price_level: string
  latitude: string
  longitude: string
  status: PlaceStatus
  category_slugs: string[]
  primary_category: string
}

function toForm(place: AdminPlace): Form {
  return {
    name: place.name,
    description: place.description,
    address: place.address,
    district: place.district,
    city: place.city,
    phone: place.phone,
    opening_hours: place.opening_hours,
    price_level: place.price_level ? String(place.price_level) : '',
    latitude: String(place.latitude),
    longitude: String(place.longitude),
    status: place.status,
    category_slugs: place.categories.map((category) => category.slug),
    primary_category: place.primary_category?.slug ?? '',
  }
}

function toPayload(values: Form) {
  return {
    ...values,
    price_level: values.price_level ? Number(values.price_level) : null,
    latitude: Number(values.latitude),
    longitude: Number(values.longitude),
  }
}

type Decision = { status: PlaceStatus; label: string; done: string; primary?: boolean }

const PUBLISH: Decision = { status: 'PUBLISHED', label: 'Publier', done: 'Lieu publié.', primary: true }
const REPUBLISH: Decision = { status: 'PUBLISHED', label: 'Republier', done: 'Lieu republié.', primary: true }

// Ce que le statut veut dire pour les utilisateurs, et les décisions proposées. Le menu Statut du formulaire
// reste là pour les autres cas.
const MODERATION: Record<PlaceStatus, { text: string; decisions: Decision[] }> = {
  PENDING: {
    text: "Proposé depuis l'appli, pas encore sur la carte.",
    decisions: [PUBLISH, { status: 'REJECTED', label: 'Rejeter', done: 'Lieu rejeté.' }],
  },
  PUBLISHED: {
    text: "Visible sur la carte, sur le site et dans l'appli.",
    decisions: [{ status: 'HIDDEN', label: 'Masquer', done: 'Lieu masqué.' }],
  },
  HIDDEN: {
    text: "Retiré de la carte et de l'appli. La personne qui l'a proposé le voit encore dans ses lieux.",
    decisions: [REPUBLISH],
  },
  REJECTED: { text: "Refusé à la validation, il n'apparaît pas sur la carte.", decisions: [PUBLISH] },
  CLOSED: { text: "Le lieu n'existe plus, il n'apparaît pas sur la carte.", decisions: [REPUBLISH] },
}

const TEXT_FIELDS: { key: keyof Form; label: string }[] = [
  { key: 'name', label: 'Nom' },
  { key: 'city', label: 'Ville' },
  { key: 'district', label: 'Quartier' },
  { key: 'address', label: 'Adresse' },
  { key: 'phone', label: 'Téléphone' },
  { key: 'opening_hours', label: 'Horaires' },
  { key: 'latitude', label: 'Latitude' },
  { key: 'longitude', label: 'Longitude' },
]

export function PlaceDetailPage() {
  const { id = '' } = useParams()
  const { data: place } = useQuery({
    queryKey: ['place', id],
    queryFn: () => api.get<AdminPlace>(`/api/admin/places/${id}/`),
  })
  const { data: categories = [] } = useQuery({
    queryKey: ['categories'],
    queryFn: () => api.get<AdminCategory[]>('/api/admin/categories/'),
  })

  if (!place) return <Skeleton className="h-96" />
  // La clé remet le formulaire à jour après chaque enregistrement.
  return <PlaceEditor key={place.updated_at} place={place} categories={categories} />
}

function PlaceEditor({ place, categories }: { place: AdminPlace; categories: AdminCategory[] }) {
  const id = place.id
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [form, setForm] = useState<Form>(() => toForm(place))
  const [errors, setErrors] = useState<ApiError | null>(null)

  function refresh(updated?: AdminPlace) {
    if (updated) queryClient.setQueryData(['place', id], updated)
    else void queryClient.invalidateQueries({ queryKey: ['place', id] })
    void queryClient.invalidateQueries({ queryKey: ['places'] })
    void queryClient.invalidateQueries({ queryKey: ['dashboard'] })
  }

  function onSaveError(error: Error) {
    if (error instanceof ApiError) setErrors(error)
    toast.error(error.message)
  }

  const save = useMutation({
    mutationFn: (values: Form) => api.patch<AdminPlace>(`/api/admin/places/${id}/`, toPayload(values)),
    onSuccess: (updated) => {
      setErrors(null)
      refresh(updated)
      toast.success('Lieu enregistré.')
    },
    onError: onSaveError,
  })

  // Une décision enregistre aussi les modifications en cours du formulaire.
  const decide = useMutation({
    mutationFn: (decision: Decision) =>
      api.patch<AdminPlace>(`/api/admin/places/${id}/`, toPayload({ ...form, status: decision.status })),
    onSuccess: (updated, decision) => {
      setErrors(null)
      refresh(updated)
      toast.success(decision.done)
    },
    onError: onSaveError,
  })

  const remove = useMutation({
    mutationFn: () => api.delete(`/api/admin/places/${id}/`),
    onSuccess: () => {
      refresh()
      toast.success('Lieu supprimé.')
      void navigate('/lieux')
    },
    onError: (error) => toast.error(error.message),
  })

  const addPhoto = useMutation({
    mutationFn: (file: File) => api.upload(`/api/places/${id}/photos/`, file),
    onSuccess: () => refresh(),
    onError: (error) => toast.error(error.message),
  })

  const deletePhoto = useMutation({
    mutationFn: (photoId: string) => api.delete(`/api/places/${id}/photos/${photoId}/`),
    onSuccess: () => refresh(),
    onError: (error) => toast.error(error.message),
  })

  const set = <K extends keyof Form>(key: K, value: Form[K]) => setForm({ ...form, [key]: value })

  function toggleCategory(slug: string, checked: boolean) {
    const slugs = checked ? [...form.category_slugs, slug] : form.category_slugs.filter((s) => s !== slug)
    const primary = slugs.includes(form.primary_category) ? form.primary_category : (slugs[0] ?? '')
    setForm({ ...form, category_slugs: slugs, primary_category: primary })
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    save.mutate(form)
  }

  const dirty = JSON.stringify(form) !== JSON.stringify(toForm(place))
  const busy = save.isPending || decide.isPending
  const moderation = MODERATION[place.status]

  const osmUrl = `https://www.openstreetmap.org/?mlat=${place.latitude}&mlon=${place.longitude}#map=18/${place.latitude}/${place.longitude}`

  return (
    <>
      <Link to="/lieux" className="flex items-center gap-1 text-sm text-muted-foreground hover:underline">
        <ArrowLeftIcon className="size-4" /> Lieux
      </Link>
      <PageHeader
        title={place.name}
        description={`Ajouté le ${formatDate(place.created_at)} par ${place.created_by?.pseudo ?? 'un admin ou un compte supprimé'}`}
      >
        {place.web_url && (
          <Button variant="outline" size="sm" nativeButton={false} render={<a href={place.web_url} target="_blank" rel="noreferrer" />}>
            Page publique <ExternalLinkIcon />
          </Button>
        )}
        <Button variant="outline" size="sm" nativeButton={false} render={<a href={osmUrl} target="_blank" rel="noreferrer" />}>
          Voir sur la carte <ExternalLinkIcon />
        </Button>
        <ConfirmButton
          variant="destructive"
          title="Supprimer ce lieu ?"
          description="Le lieu, ses photos, ses avis et ses signalements seront supprimés définitivement. Pour un lieu fermé, préfère le statut « Fermé »."
          confirmLabel="Supprimer définitivement"
          onConfirm={() => remove.mutate()}
        >
          <Trash2Icon /> Supprimer
        </ConfirmButton>
      </PageHeader>

      <ModerationBar
        status={PLACE_STATUS[place.status]}
        actions={moderation.decisions.map((decision) => (
          <Button
            key={decision.status}
            size="sm"
            variant={decision.primary ? 'default' : 'outline'}
            disabled={busy}
            onClick={() => decide.mutate(decision)}
          >
            {dirty ? `Enregistrer et ${decision.label.toLowerCase()}` : decision.label}
          </Button>
        ))}
      >
        {moderation.text}
      </ModerationBar>

      <form onSubmit={submit} className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Informations</CardTitle>
          </CardHeader>
          <CardContent className="grid gap-4 sm:grid-cols-2">
            {TEXT_FIELDS.map(({ key, label }) => (
              <div key={key} className="flex flex-col gap-1.5">
                <Label htmlFor={key}>{label}</Label>
                <Input
                  id={key}
                  value={form[key] as string}
                  onChange={(e) => set(key, e.target.value as never)}
                  aria-invalid={Boolean(errors?.field(key))}
                />
                {errors?.field(key) && <p className="text-xs text-destructive">{errors.field(key)}</p>}
              </div>
            ))}
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="price_level">Prix</Label>
              <NativeSelect id="price_level" value={form.price_level} onChange={(e) => set('price_level', e.target.value)}>
                <option value="">Non renseigné</option>
                <option value="1">Petit prix</option>
                <option value="2">Prix moyen</option>
                <option value="3">Prix élevé</option>
              </NativeSelect>
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="status">Statut</Label>
              <NativeSelect id="status" value={form.status} onChange={(e) => set('status', e.target.value as PlaceStatus)}>
                {Object.entries(PLACE_STATUS).map(([value, { label }]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </NativeSelect>
            </div>
            <div className="flex flex-col gap-1.5 sm:col-span-2">
              <Label htmlFor="description">Description</Label>
              <Textarea id="description" rows={4} value={form.description} onChange={(e) => set('description', e.target.value)} />
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Catégories</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-3">
            {categories.map((category) => (
              <label key={category.id} className="flex items-center gap-2 text-sm">
                <Checkbox
                  checked={form.category_slugs.includes(category.slug)}
                  onCheckedChange={(checked) => toggleCategory(category.slug, checked)}
                />
                <CategoryIcon url={category.icon_url} color={category.color} className="size-6 border-2" />
                <span>{category.name}</span>
                {!category.is_active && <StatusBadge tone="neutral" label="masquée" />}
              </label>
            ))}
            {errors?.field('category_slugs') && <p className="text-xs text-destructive">{errors.field('category_slugs')}</p>}
            <div className="flex flex-col gap-1.5 pt-2">
              <Label htmlFor="primary_category">Catégorie principale (couleur et icône sur la carte)</Label>
              <NativeSelect
                id="primary_category"
                value={form.primary_category}
                onChange={(e) => set('primary_category', e.target.value)}
                disabled={form.category_slugs.length === 0}
              >
                {form.category_slugs.map((slug) => (
                  <option key={slug} value={slug}>
                    {categories.find((category) => category.slug === slug)?.name ?? slug}
                  </option>
                ))}
              </NativeSelect>
            </div>
          </CardContent>
        </Card>

        <div className="flex justify-end gap-2 lg:col-span-3">
          <Button type="button" variant="outline" onClick={() => setForm(toForm(place))}>
            Annuler les changements
          </Button>
          <Button type="submit" disabled={busy}>
            {save.isPending ? 'Enregistrement…' : 'Enregistrer'}
          </Button>
        </div>
      </form>

      <Card>
        <CardHeader>
          <CardTitle>Photos ({place.photos.length})</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {place.photos.map((photo) => (
              <figure key={photo.id} className="relative overflow-hidden rounded-lg border">
                <img src={photo.image_url} alt="" className="aspect-[4/3] w-full object-cover" loading="lazy" />
                <ConfirmButton
                  variant="destructive"
                  size="xs"
                  title="Supprimer cette photo ?"
                  description="La photo sera supprimée définitivement."
                  confirmLabel="Supprimer"
                  onConfirm={() => deletePhoto.mutate(photo.id)}
                >
                  Supprimer
                </ConfirmButton>
              </figure>
            ))}
          </div>
          <div className="flex items-center gap-2">
            <Input
              type="file"
              accept="image/jpeg,image/png,image/webp"
              className="max-w-xs"
              disabled={addPhoto.isPending}
              onChange={(event) => {
                const file = event.target.files?.[0]
                if (file) addPhoto.mutate(file)
                event.target.value = ''
              }}
            />
            <span className="text-xs text-muted-foreground">JPEG, PNG ou WebP, 8 Mo maximum.</span>
          </div>
        </CardContent>
      </Card>
    </>
  )
}
