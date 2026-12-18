import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { PencilIcon, PlusIcon, Trash2Icon } from 'lucide-react'
import { useEffect, useMemo, useState, type FormEvent } from 'react'
import { toast } from 'sonner'

import { CategoryIcon } from '@/components/category-icon'
import { ConfirmButton } from '@/components/confirm-button'
import { EmptyRow, PageHeader } from '@/components/page-header'
import { SelectionBar } from '@/components/selection-bar'
import { Button } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Switch } from '@/components/ui/switch'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { ApiError, api } from '@/lib/api'
import { countLabel } from '@/lib/labels'
import { useSelection } from '@/lib/selection'
import type { AdminCategory, LibraryIcon, MapAppearance } from '@/lib/types'
import { cn } from '@/lib/utils'

type Draft = Pick<
  AdminCategory,
  'name' | 'slug' | 'icon' | 'color' | 'display_order' | 'is_active' | 'rating_unit' | 'rating_criteria' | 'rating_verdicts'
>

const DEFAULT_VERDICTS = [
  'À éviter',
  'Bof, ça dépanne',
  'Correct',
  'Très bon',
  'Le meilleur de la ville',
]

const EMPTY: Draft = {
  name: '',
  slug: '',
  icon: 'plat',
  color: '#C45C26',
  display_order: 0,
  is_active: true,
  rating_unit: 'étoile',
  rating_criteria: ['Qualité', 'Service', 'Ambiance', 'Prix'],
  rating_verdicts: [...DEFAULT_VERDICTS],
}

// Bibliothèque : fichiers SVG de backend/static/icons/categories/ (en ajouter un suffit à le proposer ici).
function IconPicker({ value, color, onChange }: { value: string; color: string; onChange: (key: string) => void }) {
  const { data: icons = [] } = useQuery({
    queryKey: ['category-icons'],
    queryFn: () => api.get<LibraryIcon[]>('/api/admin/category-icons/'),
    staleTime: Infinity,
  })
  return (
    <div role="radiogroup" aria-label="Icône de la bibliothèque" className="grid grid-cols-6 gap-2">
      {icons.map((icon) => (
        <button
          key={icon.key}
          type="button"
          role="radio"
          aria-checked={value === icon.key}
          title={icon.label}
          onClick={() => onChange(icon.key)}
          className={cn(
            'flex flex-col items-center gap-1 rounded-md border p-1.5 text-[11px] text-muted-foreground hover:bg-muted',
            value === icon.key && 'border-primary bg-muted text-foreground',
          )}
        >
          <CategoryIcon url={icon.url} color={color} className="size-9" />
          <span className="w-full truncate">{icon.label}</span>
        </button>
      ))}
    </div>
  )
}

function slugify(value: string): string {
  return value
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '')
}

function CategoryDialog({ category, open, onClose }: { category: AdminCategory | null; open: boolean; onClose: () => void }) {
  const queryClient = useQueryClient()
  const [draft, setDraft] = useState<Draft>(() =>
    category
      ? {
          name: category.name,
          slug: category.slug,
          icon: category.icon,
          color: category.color,
          display_order: category.display_order,
          is_active: category.is_active,
          rating_unit: category.rating_unit || EMPTY.rating_unit,
          rating_criteria: category.rating_criteria?.length
            ? category.rating_criteria
            : EMPTY.rating_criteria,
          rating_verdicts:
            category.rating_verdicts?.length === 5
              ? category.rating_verdicts
              : [...DEFAULT_VERDICTS],
        }
      : EMPTY,
  )
  // Texte tel qu'il est tapé : le découper à chaque touche effaçait la virgule et l'espace en fin de saisie.
  const [criteria, setCriteria] = useState(draft.rating_criteria.join(', '))
  const [image, setImage] = useState<File | null>(null)
  const [removeImage, setRemoveImage] = useState(false)
  // Changer la clé vide le champ fichier quand on retire l'image choisie.
  const [imageInputKey, setImageInputKey] = useState(0)
  const imagePreview = useMemo(() => (image ? URL.createObjectURL(image) : null), [image])
  useEffect(() => () => {
    if (imagePreview) URL.revokeObjectURL(imagePreview)
  }, [imagePreview])
  const shownImage = imagePreview ?? (removeImage ? null : category?.image_url ?? null)
  const [iconFile, setIconFile] = useState<File | null>(null)
  const [removeIconFile, setRemoveIconFile] = useState(false)
  const [errors, setErrors] = useState<ApiError | null>(null)

  const save = useMutation({
    mutationFn: async () => {
      const body: Draft = {
        ...draft,
        rating_criteria: criteria.split(',').map((item) => item.trim()).filter(Boolean),
      }
      const saved = category
        ? await api.patch<AdminCategory>(`/api/admin/categories/${category.id}/`, body)
        : await api.post<AdminCategory>('/api/admin/categories/', body)
      if (image) await api.upload(`/api/admin/categories/${saved.id}/image/`, image)
      else if (removeImage && category?.image_url) await api.delete(`/api/admin/categories/${saved.id}/image/`)
      if (iconFile) await api.upload(`/api/admin/categories/${saved.id}/icon/`, iconFile, 'icon_file')
      else if (removeIconFile) await api.delete(`/api/admin/categories/${saved.id}/icon/`)
      return saved
    },
    onSuccess: () => {
      toast.success('Catégorie enregistrée.')
      void queryClient.invalidateQueries({ queryKey: ['categories'] })
      onClose()
    },
    onError: (error) => {
      if (error instanceof ApiError) setErrors(error)
      toast.error(error.message)
    },
  })

  const set = <K extends keyof Draft>(key: K, value: Draft[K]) => setDraft({ ...draft, [key]: value })

  function submit(event: FormEvent) {
    event.preventDefault()
    save.mutate()
  }

  const fieldError = (name: string) =>
    errors?.field(name) && <p className="text-xs text-destructive">{errors.field(name)}</p>

  return (
    <Dialog open={open} onOpenChange={(next) => !next && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-xl">
        <DialogHeader>
          <DialogTitle>{category ? `Modifier « ${category.name} »` : 'Nouvelle catégorie'}</DialogTitle>
        </DialogHeader>
        <form id="category-form" className="grid gap-4 sm:grid-cols-2" onSubmit={submit}>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="cat-name">Nom</Label>
            <Input
              id="cat-name"
              required
              value={draft.name}
              onChange={(e) => setDraft({ ...draft, name: e.target.value, slug: category ? draft.slug : slugify(e.target.value) })}
            />
            {fieldError('name')}
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="cat-slug">Identifiant (dans les adresses)</Label>
            <Input id="cat-slug" required value={draft.slug} onChange={(e) => set('slug', e.target.value)} />
            {fieldError('slug')}
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="cat-color">Couleur</Label>
            <div className="flex gap-2">
              <input
                type="color"
                aria-label="Choisir la couleur"
                value={draft.color}
                onChange={(e) => set('color', e.target.value.toUpperCase())}
                className="h-8 w-10 rounded border"
              />
              <Input id="cat-color" required value={draft.color} onChange={(e) => set('color', e.target.value)} />
            </div>
            {fieldError('color')}
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="cat-order">Ordre d'affichage</Label>
            <Input
              id="cat-order"
              type="number"
              min={0}
              value={draft.display_order}
              onChange={(e) => set('display_order', Number(e.target.value))}
            />
          </div>
          <div className="flex items-center gap-2 pt-6">
            <Switch id="cat-active" checked={draft.is_active} onCheckedChange={(checked) => set('is_active', checked)} />
            <Label htmlFor="cat-active">Visible dans l'appli et sur le site</Label>
          </div>
          <div className="flex flex-col gap-1.5 sm:col-span-2">
            <Label>Icône sur la carte</Label>
            <IconPicker value={draft.icon} color={draft.color} onChange={(key) => set('icon', key)} />
            {fieldError('icon')}
          </div>
          <div className="flex flex-col gap-1.5 sm:col-span-2">
            <Label htmlFor="cat-icon-file">Ou ta propre icône (SVG ou PNG), à la place de celle de la bibliothèque</Label>
            {category?.has_custom_icon && !removeIconFile && !iconFile ? (
              <div className="flex items-center gap-2 text-sm">
                <CategoryIcon url={category.icon_url} color={draft.color} />
                <span className="text-muted-foreground">Icône personnalisée en place.</span>
                <Button type="button" size="sm" variant="outline" onClick={() => setRemoveIconFile(true)}>
                  <Trash2Icon /> Revenir à la bibliothèque
                </Button>
              </div>
            ) : (
              <Input
                id="cat-icon-file"
                type="file"
                accept="image/svg+xml,.svg,image/png,.png"
                onChange={(e) => setIconFile(e.target.files?.[0] ?? null)}
              />
            )}
            {fieldError('icon_file')}
          </div>
          <div className="flex flex-col gap-1.5 sm:col-span-2">
            <Label htmlFor="cat-image">Image de l'accueil</Label>
            <p className="text-xs text-muted-foreground">
              L'appli la montre quand un lieu de cette catégorie n'a pas encore de photo. Sans image, elle garde son dessin.
            </p>
            {shownImage && (
              <img
                src={shownImage}
                alt="Aperçu de l'image de l'accueil"
                className="aspect-[3/2] w-full rounded-lg border object-cover"
              />
            )}
            <div className="flex items-center gap-2">
              <Input
                key={imageInputKey}
                id="cat-image"
                type="file"
                accept="image/jpeg,image/png,image/webp"
                onChange={(e) => {
                  setImage(e.target.files?.[0] ?? null)
                  setRemoveImage(false)
                }}
              />
              {shownImage && (
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={() => {
                    setImage(null)
                    setImageInputKey((key) => key + 1)
                    setRemoveImage(true)
                  }}
                >
                  <Trash2Icon /> Retirer
                </Button>
              )}
            </div>
            {removeImage && category?.image_url && (
              <p className="text-xs text-muted-foreground">L'image partira à l'enregistrement.</p>
            )}
            {fieldError('image')}
          </div>
          <div className="sm:col-span-2 border-t pt-4">
            <p className="mb-3 text-sm font-medium">Notation dans l'appli</p>
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="cat-unit">Unité de note (singulier)</Label>
                <Input
                  id="cat-unit"
                  required
                  placeholder="groin, thon, mousse…"
                  value={draft.rating_unit}
                  onChange={(e) => set('rating_unit', e.target.value)}
                />
                {fieldError('rating_unit')}
              </div>
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="cat-criteria">Critères (séparés par des virgules)</Label>
                <Input
                  id="cat-criteria"
                  required
                  placeholder="Tendre, Cuisson, Piment, Prix"
                  value={criteria}
                  onChange={(e) => setCriteria(e.target.value)}
                />
                {fieldError('rating_criteria')}
              </div>
              {draft.rating_verdicts.map((verdict, index) => (
                <div key={index} className="flex flex-col gap-1.5 sm:col-span-2">
                  <Label htmlFor={`cat-verdict-${index}`}>Verdict note {index + 1}</Label>
                  <Input
                    id={`cat-verdict-${index}`}
                    required
                    value={verdict}
                    onChange={(e) => {
                      const next = [...draft.rating_verdicts]
                      next[index] = e.target.value
                      set('rating_verdicts', next)
                    }}
                  />
                </div>
              ))}
              {fieldError('rating_verdicts')}
            </div>
          </div>
        </form>
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            Annuler
          </Button>
          <Button type="submit" form="category-form" disabled={save.isPending}>
            Enregistrer
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function UserLocationIconCard() {
  const queryClient = useQueryClient()
  const { data, isLoading } = useQuery({
    queryKey: ['map-appearance'],
    queryFn: () => api.get<MapAppearance>('/api/admin/map-appearance/'),
  })

  const upload = useMutation({
    mutationFn: (file: File) =>
      api.upload<MapAppearance>('/api/admin/map-appearance/user-location-icon/', file, 'icon_file'),
    onSuccess: () => {
      toast.success('Icône de position enregistrée.')
      void queryClient.invalidateQueries({ queryKey: ['map-appearance'] })
    },
    onError: (error) => toast.error(error.message),
  })

  const reset = useMutation({
    mutationFn: () => api.delete('/api/admin/map-appearance/user-location-icon/'),
    onSuccess: () => {
      toast.success('Icône par défaut rétablie.')
      void queryClient.invalidateQueries({ queryKey: ['map-appearance'] })
    },
    onError: (error) => toast.error(error.message),
  })

  return (
    <div className="mb-6 rounded-xl border bg-card p-4">
      <div className="flex flex-wrap items-center gap-4">
        <div className="flex size-14 items-center justify-center overflow-hidden rounded-full bg-muted">
          {isLoading || !data ? (
            <span className="text-xs text-muted-foreground">…</span>
          ) : (
            <img src={data.user_location_icon_url} alt="" className="size-12 object-contain" />
          )}
        </div>
        <div className="min-w-0 flex-1">
          <p className="font-medium">Icône « moi » sur la carte</p>
          <p className="text-sm text-muted-foreground">
            Pastille de la position GPS dans l'appli. SVG ou PNG. Sans fichier envoyé, l'icône citron par défaut s'affiche.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <label
            className={cn(
              'inline-flex h-9 cursor-pointer items-center justify-center rounded-md border bg-background px-4 text-sm font-medium shadow-xs',
              upload.isPending && 'pointer-events-none opacity-50',
            )}
          >
            {upload.isPending ? 'Envoi…' : 'Choisir un fichier'}
            <input
              type="file"
              accept=".svg,.png,image/svg+xml,image/png"
              className="sr-only"
              disabled={upload.isPending}
              onChange={(e) => {
                const file = e.target.files?.[0]
                e.target.value = ''
                if (file) upload.mutate(file)
              }}
            />
          </label>
          {data?.has_custom_user_location_icon ? (
            <Button
              variant="ghost"
              disabled={reset.isPending}
              onClick={() => reset.mutate()}
            >
              Réinitialiser
            </Button>
          ) : null}
        </div>
      </div>
    </div>
  )
}

export function CategoriesPage() {
  const queryClient = useQueryClient()
  const [editing, setEditing] = useState<AdminCategory | null>(null)
  const [creating, setCreating] = useState(false)

  const { data: categories = [], isLoading } = useQuery({
    queryKey: ['categories'],
    queryFn: () => api.get<AdminCategory[]>('/api/admin/categories/'),
  })
  const selection = useSelection(categories)

  const setVisibility = useMutation({
    mutationFn: (is_active: boolean) =>
      api.post<{ updated: number }>('/api/admin/categories/visibility/', { ids: selection.ids, is_active }),
    onSuccess: (result, is_active) => {
      toast.success(
        is_active
          ? `${countLabel(result.updated, 'catégorie visible', 'catégories visibles')}.`
          : `${countLabel(result.updated, 'catégorie masquée', 'catégories masquées')}.`,
      )
      selection.clear()
      void queryClient.invalidateQueries({ queryKey: ['categories'] })
    },
    onError: (error) => toast.error(error.message),
  })

  const removeMany = useMutation({
    mutationFn: () => api.post<{ deleted: number; kept: string[] }>('/api/admin/categories/delete/', { ids: selection.ids }),
    onSuccess: (result) => {
      if (result.deleted) toast.success(`${countLabel(result.deleted, 'catégorie supprimée', 'catégories supprimées')}.`)
      if (result.kept.length) {
        toast.warning(`Gardées car des lieux les utilisent : ${result.kept.join(', ')}. Masque-les plutôt.`)
      }
      selection.clear()
      void queryClient.invalidateQueries({ queryKey: ['categories'] })
    },
    onError: (error) => toast.error(error.message),
  })
  const busy = setVisibility.isPending || removeMany.isPending

  const toggle = useMutation({
    mutationFn: ({ id, is_active }: { id: string; is_active: boolean }) =>
      api.patch<AdminCategory>(`/api/admin/categories/${id}/`, { is_active }),
    onSuccess: (category) => {
      toast.success(category.is_active ? `« ${category.name} » est de nouveau visible.` : `« ${category.name} » est masquée.`)
      void queryClient.invalidateQueries({ queryKey: ['categories'] })
    },
    onError: (error) => toast.error(error.message),
  })

  const remove = useMutation({
    mutationFn: (id: string) => api.delete(`/api/admin/categories/${id}/`),
    onSuccess: () => {
      toast.success('Catégorie supprimée.')
      void queryClient.invalidateQueries({ queryKey: ['categories'] })
    },
    onError: (error) => toast.error(error.message),
  })

  return (
    <>
      <PageHeader
        title="Catégories"
        description="L'icône et la couleur de la catégorie principale d'un lieu forment sa pastille sur la carte. Une catégorie masquée disparaît de l'appli et du site, ses lieux restent sur la carte."
      >
        <Button onClick={() => setCreating(true)}>
          <PlusIcon /> Nouvelle catégorie
        </Button>
      </PageHeader>

      <UserLocationIconCard />

      <Table>
        <TableHeader>
          <TableRow>
            <TableHead className="w-8">
              <Checkbox aria-label="Tout sélectionner" {...selection.all} />
            </TableHead>
            <TableHead>Icône</TableHead>
            <TableHead>Image</TableHead>
            <TableHead>Nom</TableHead>
            <TableHead>Identifiant</TableHead>
            <TableHead className="text-right">Lieux publiés</TableHead>
            <TableHead className="text-right">Ordre</TableHead>
            <TableHead>Visible</TableHead>
            <TableHead className="text-right">Actions</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {categories.map((category) => (
            <TableRow
              key={category.id}
              data-state={selection.has(category.id) ? 'selected' : undefined}
              className={cn(!category.is_active && 'text-muted-foreground')}
            >
              <TableCell>
                <Checkbox
                  aria-label={`Sélectionner ${category.name}`}
                  checked={selection.has(category.id)}
                  onCheckedChange={(checked) => selection.toggle(category.id, checked)}
                />
              </TableCell>
              <TableCell>
                <CategoryIcon url={category.icon_url} color={category.color} className={cn(!category.is_active && 'opacity-50 grayscale')} />
              </TableCell>
              <TableCell>
                {category.image_url ? (
                  <img
                    src={category.image_url}
                    alt=""
                    loading="lazy"
                    className={cn('h-9 w-14 rounded-md border object-cover', !category.is_active && 'opacity-50 grayscale')}
                  />
                ) : (
                  <span className="text-xs text-muted-foreground">Dessin de l'appli</span>
                )}
              </TableCell>
              <TableCell className="font-medium">{category.name}</TableCell>
              <TableCell className="text-muted-foreground">{category.slug}</TableCell>
              <TableCell className="text-right tabular-nums">{category.place_count}</TableCell>
              <TableCell className="text-right tabular-nums">{category.display_order}</TableCell>
              <TableCell>
                <label className="inline-flex items-center gap-2">
                  <Switch
                    checked={category.is_active}
                    disabled={toggle.isPending}
                    onCheckedChange={(checked) => toggle.mutate({ id: category.id, is_active: checked })}
                    aria-label={`Afficher « ${category.name} » dans l'appli et sur le site`}
                  />
                  <span className="text-sm">{category.is_active ? 'Oui' : 'Masquée'}</span>
                </label>
              </TableCell>
              <TableCell>
                <div className="flex justify-end gap-1">
                  <Button size="sm" variant="outline" onClick={() => setEditing(category)}>
                    <PencilIcon /> Modifier
                  </Button>
                  <ConfirmButton
                    variant="destructive"
                    title={`Supprimer « ${category.name} » ?`}
                    description="Impossible si des lieux l'utilisent : désactive-la dans ce cas."
                    confirmLabel="Supprimer"
                    onConfirm={() => remove.mutate(category.id)}
                  >
                    Supprimer
                  </ConfirmButton>
                </div>
              </TableCell>
            </TableRow>
          ))}
          {!isLoading && categories.length === 0 && <EmptyRow colSpan={9}>Aucune catégorie. Crée la première.</EmptyRow>}
        </TableBody>
      </Table>
      {selection.count > 0 && (
        <SelectionBar label={countLabel(selection.count, 'catégorie sélectionnée', 'catégories sélectionnées')} onClear={selection.clear}>
          <Button size="sm" variant="outline" disabled={busy} onClick={() => setVisibility.mutate(true)}>
            Afficher
          </Button>
          <Button size="sm" variant="outline" disabled={busy} onClick={() => setVisibility.mutate(false)}>
            Masquer
          </Button>
          <ConfirmButton
            variant="destructive"
            disabled={busy}
            title={`Supprimer ${countLabel(selection.count, 'catégorie', 'catégories')} ?`}
            description="Celles qu'un lieu utilise encore seront gardées : masque-les plutôt."
            confirmLabel="Supprimer"
            onConfirm={() => removeMany.mutate()}
          >
            Supprimer
          </ConfirmButton>
        </SelectionBar>
      )}

      {(creating || editing) && (
        <CategoryDialog
          key={editing?.id ?? 'new'}
          category={editing}
          open
          onClose={() => {
            setCreating(false)
            setEditing(null)
          }}
        />
      )}
    </>
  )
}
