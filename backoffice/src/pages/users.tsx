import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { PlusIcon } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { useSearchParams } from 'react-router'
import { toast } from 'sonner'

import { ConfirmButton } from '@/components/confirm-button'
import { NativeSelect } from '@/components/native-select'
import { EmptyRow, PageHeader } from '@/components/page-header'
import { Pager } from '@/components/pager'
import { StatusBadge } from '@/components/status-badge'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { api } from '@/lib/api'
import { useAuth } from '@/lib/auth'
import { ROLE_LABEL, formatDate, formatDay, loginMethods } from '@/lib/labels'
import type { AdminUser, Page, Role } from '@/lib/types'

const emptyForm = {
  pseudo: '',
  email: '',
  password: '',
  role: 'USER' as Role,
}

export function UsersPage() {
  const { user: me, can } = useAuth()
  const [params, setParams] = useSearchParams()
  const q = params.get('q') ?? ''
  const role = params.get('role') ?? ''
  const page = Number(params.get('page') ?? 1)
  const [search, setSearch] = useState(q)
  const [open, setOpen] = useState(false)
  const [form, setForm] = useState(emptyForm)
  const queryClient = useQueryClient()
  const canUpdate = can('user.update')
  const canCreate = can('user.create')

  const { data, isLoading } = useQuery({
    queryKey: ['users', q, role, page],
    queryFn: () => api.get<Page<AdminUser>>('/api/admin/users/', { q, role, page }),
    placeholderData: keepPreviousData,
  })

  const update = useMutation({
    mutationFn: ({ id, changes }: { id: string; changes: Partial<Pick<AdminUser, 'role' | 'is_active'>> }) =>
      api.patch<AdminUser>(`/api/admin/users/${id}/`, changes),
    onSuccess: () => {
      toast.success('Compte mis à jour.')
      void queryClient.invalidateQueries({ queryKey: ['users'] })
    },
    onError: (error) => toast.error(error.message),
  })

  const create = useMutation({
    mutationFn: (body: typeof emptyForm) => api.post<AdminUser>('/api/admin/users/', body),
    onSuccess: (user) => {
      toast.success(`Compte ${user.pseudo} créé.`)
      setOpen(false)
      setForm(emptyForm)
      void queryClient.invalidateQueries({ queryKey: ['users'] })
    },
    onError: (error) => toast.error(error.message),
  })

  function filter(changes: Record<string, string>) {
    const next = new URLSearchParams(params)
    for (const [key, value] of Object.entries(changes)) {
      if (value) next.set(key, value)
      else next.delete(key)
    }
    if (!('page' in changes)) next.delete('page')
    setParams(next)
  }

  function submitCreate(event: FormEvent) {
    event.preventDefault()
    create.mutate(form)
  }

  const rows = data?.results ?? []

  return (
    <>
      <PageHeader title="Utilisateurs" description="Un compte désactivé ne peut plus se connecter et il est déconnecté de tous ses appareils.">
        <form
          className="flex gap-2"
          onSubmit={(event) => {
            event.preventDefault()
            filter({ q: search.trim() })
          }}
        >
          <Input placeholder="Pseudo ou email" value={search} onChange={(e) => setSearch(e.target.value)} className="w-56" />
          <Button type="submit" variant="outline">
            Chercher
          </Button>
        </form>
        <NativeSelect value={role} onChange={(e) => filter({ role: e.target.value })} aria-label="Filtrer par rôle">
          <option value="">Tous les rôles</option>
          <option value="USER">Utilisateurs</option>
          <option value="SUPER_ADMIN">Super Admin</option>
        </NativeSelect>
        {canCreate && (
          <Dialog open={open} onOpenChange={setOpen}>
            <DialogTrigger render={<Button />}>
              <PlusIcon data-icon="inline-start" />
              Créer
            </DialogTrigger>
            <DialogContent className="sm:max-w-md">
              <form onSubmit={submitCreate} className="flex flex-col gap-4">
                <DialogHeader>
                  <DialogTitle>Nouveau compte</DialogTitle>
                  <DialogDescription>Un email et un mot de passe suffisent : la personne pourra se connecter tout de suite.</DialogDescription>
                </DialogHeader>
                <div className="flex flex-col gap-3">
                  <div className="flex flex-col gap-2">
                    <Label htmlFor="new-pseudo">Pseudo</Label>
                    <Input
                      id="new-pseudo"
                      required
                      minLength={3}
                      value={form.pseudo}
                      onChange={(e) => setForm({ ...form, pseudo: e.target.value })}
                    />
                  </div>
                  <div className="flex flex-col gap-2">
                    <Label htmlFor="new-email">Email</Label>
                    <Input
                      id="new-email"
                      type="email"
                      required
                      value={form.email}
                      onChange={(e) => setForm({ ...form, email: e.target.value })}
                    />
                  </div>
                  <div className="flex flex-col gap-2">
                    <Label htmlFor="new-password">Mot de passe</Label>
                    <Input
                      id="new-password"
                      type="password"
                      required
                      autoComplete="new-password"
                      value={form.password}
                      onChange={(e) => setForm({ ...form, password: e.target.value })}
                    />
                  </div>
                  <div className="flex flex-col gap-2">
                    <Label htmlFor="new-role">Rôle</Label>
                    <NativeSelect
                      id="new-role"
                      value={form.role}
                      onChange={(e) => setForm({ ...form, role: e.target.value as Role })}
                    >
                      <option value="USER">Utilisateur</option>
                      <option value="SUPER_ADMIN">Super Admin</option>
                    </NativeSelect>
                  </div>
                </div>
                <DialogFooter>
                  <Button type="button" variant="outline" onClick={() => setOpen(false)}>
                    Annuler
                  </Button>
                  <Button type="submit" disabled={create.isPending}>
                    {create.isPending ? 'Création…' : 'Créer le compte'}
                  </Button>
                </DialogFooter>
              </form>
            </DialogContent>
          </Dialog>
        )}
      </PageHeader>

      <div className="flex flex-wrap gap-2">
        {(['', 'USER', 'SUPER_ADMIN'] as const).map((tab) => (
          <Button
            key={tab || 'all'}
            type="button"
            size="sm"
            variant={role === tab ? 'default' : 'outline'}
            onClick={() => filter({ role: tab })}
          >
            {tab === '' ? 'Tous' : ROLE_LABEL[tab]}
          </Button>
        ))}
      </div>

      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Compte</TableHead>
            <TableHead className="hidden lg:table-cell">Connexion</TableHead>
            <TableHead>Rôle</TableHead>
            <TableHead className="hidden xl:table-cell">Inscrit le</TableHead>
            <TableHead className="hidden lg:table-cell">Dernière connexion</TableHead>
            <TableHead className="text-right">Actions</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.map((account) => {
            const isMe = account.id === me?.id
            const nextRole: Role = account.role === 'SUPER_ADMIN' ? 'USER' : 'SUPER_ADMIN'
            return (
              <TableRow key={account.id}>
                <TableCell>
                  <div className="font-medium">
                    {account.pseudo} {!account.is_active && <StatusBadge tone="danger" label="Désactivé" className="ml-1" />}
                  </div>
                  <div className="text-xs text-muted-foreground">{account.email ?? 'Pas d\'email'}</div>
                </TableCell>
                <TableCell className="hidden lg:table-cell">{loginMethods(account) || <span className="text-muted-foreground">Aucune</span>}</TableCell>
                <TableCell>
                  <StatusBadge tone={account.role === 'SUPER_ADMIN' ? 'brand' : 'neutral'} label={ROLE_LABEL[account.role]} />
                </TableCell>
                <TableCell className="hidden whitespace-nowrap xl:table-cell">{formatDay(account.created_at)}</TableCell>
                <TableCell className="hidden whitespace-nowrap lg:table-cell">{formatDate(account.last_login)}</TableCell>
                <TableCell>
                  {!isMe && canUpdate && (
                    <div className="flex justify-end gap-1">
                      <ConfirmButton
                        title={
                          nextRole === 'SUPER_ADMIN'
                            ? `Rendre ${account.pseudo} Super Admin ?`
                            : `Retirer le Super Admin de ${account.pseudo} ?`
                        }
                        description={
                          nextRole === 'SUPER_ADMIN'
                            ? 'Cette personne aura tous les droits dans le backoffice et dans l\'admin Django.'
                            : 'Cette personne n\'aura plus accès au backoffice.'
                        }
                        confirmLabel={nextRole === 'SUPER_ADMIN' ? 'Rendre Super Admin' : 'Retirer le rôle'}
                        onConfirm={() => update.mutate({ id: account.id, changes: { role: nextRole } })}
                      >
                        {nextRole === 'SUPER_ADMIN' ? 'Rendre Super Admin' : 'Retirer Super Admin'}
                      </ConfirmButton>
                      <ConfirmButton
                        variant={account.is_active ? 'destructive' : 'outline'}
                        title={account.is_active ? `Désactiver ${account.pseudo} ?` : `Réactiver ${account.pseudo} ?`}
                        description={
                          account.is_active
                            ? 'Le compte ne pourra plus se connecter. Ses avis restent visibles.'
                            : 'Le compte pourra de nouveau se connecter.'
                        }
                        confirmLabel={account.is_active ? 'Désactiver' : 'Réactiver'}
                        onConfirm={() => update.mutate({ id: account.id, changes: { is_active: !account.is_active } })}
                      >
                        {account.is_active ? 'Désactiver' : 'Réactiver'}
                      </ConfirmButton>
                    </div>
                  )}
                </TableCell>
              </TableRow>
            )
          })}
          {!isLoading && rows.length === 0 && <EmptyRow colSpan={6}>Aucun compte.</EmptyRow>}
        </TableBody>
      </Table>
      <Pager page={page} data={data} onChange={(next) => filter({ page: String(next) })} />
    </>
  )
}
