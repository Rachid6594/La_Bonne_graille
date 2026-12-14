import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CheckIcon, MinusIcon } from 'lucide-react'
import { useMemo, useState } from 'react'
import { toast } from 'sonner'

import { PageHeader } from '@/components/page-header'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { ApiError, api } from '@/lib/api'
import { countLabel, ROLE_LABEL } from '@/lib/labels'
import type { Role } from '@/lib/types'
import { cn } from '@/lib/utils'

interface AdminRole {
  code: Role
  label: string
  permissions: string[]
  is_system: boolean
}

interface RoleMatrix {
  resources: { code: string; label: string }[]
  actions: { code: string; label: string }[]
  roles: AdminRole[]
}

// Une phrase pour dire à qui sert chaque rôle, à la place du code technique.
const ROLE_SUMMARY: Record<string, string> = {
  SUPER_ADMIN: "L'équipe GrailleMap : accès complet au backoffice et à l'admin Django.",
  USER: "Les personnes qui utilisent l'appli : proposer des lieux, donner leur avis, garder leurs favoris.",
}

function RoleCard({ role, resources, actions }: { role: AdminRole; resources: RoleMatrix['resources']; actions: RoleMatrix['actions'] }) {
  const queryClient = useQueryClient()
  // Repart des droits du serveur à chaque rechargement : la page change la `key` de la carte.
  const [local, setLocal] = useState(() => new Set(role.permissions))

  const save = useMutation({
    mutationFn: (permissions: string[]) =>
      api.put<AdminRole>(`/api/admin/roles/${role.code}/permissions/`, { permissions }),
    onSuccess: (updated) => {
      setLocal(new Set(updated.permissions))
      void queryClient.invalidateQueries({ queryKey: ['roles'] })
      toast.success(`Droits de « ${ROLE_LABEL[role.code] ?? role.label} » enregistrés.`)
    },
    onError: (error) => {
      setLocal(new Set(role.permissions))
      toast.error(error instanceof ApiError ? error.message : 'Enregistrement impossible.')
    },
  })

  function toggle(code: string) {
    const next = new Set(local)
    if (next.has(code)) next.delete(code)
    else next.add(code)
    setLocal(next)
    save.mutate([...next].sort())
  }

  return (
    <section className="overflow-hidden rounded-xl border bg-card">
      <header className="flex items-center justify-between gap-3 border-b bg-muted/40 px-4 py-3">
        <div>
          <h2 className="font-heading text-base font-semibold">{ROLE_LABEL[role.code] ?? role.label}</h2>
          <p className="text-xs text-muted-foreground">{ROLE_SUMMARY[role.code] ?? ''}</p>
        </div>
        <span className="text-xs text-muted-foreground tabular-nums">{countLabel(local.size, 'droit', 'droits')}</span>
      </header>
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Rubrique</TableHead>
            {actions.map((action) => (
              <TableHead key={action.code} className="text-center">
                {action.label}
              </TableHead>
            ))}
          </TableRow>
        </TableHeader>
        <TableBody>
          {resources.map((resource) => (
            <TableRow key={resource.code}>
              <TableCell className="font-medium">{resource.label}</TableCell>
              {actions.map((action) => {
                const code = `${resource.code}.${action.code}`
                const ok = local.has(code)
                return (
                  <TableCell key={action.code} className="text-center">
                    <button
                      type="button"
                      disabled={save.isPending}
                      onClick={() => toggle(code)}
                      className={cn(
                        'inline-flex size-8 items-center justify-center rounded-md text-sm font-semibold transition-colors',
                        'hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
                        ok ? 'text-success' : 'text-muted-foreground/40',
                        save.isPending && 'opacity-60',
                      )}
                      aria-pressed={ok}
                      aria-label={`${resource.label} : ${action.label.toLowerCase()}`}
                      title={ok ? 'Retirer ce droit' : 'Donner ce droit'}
                    >
                      {ok ? <CheckIcon className="size-4" /> : <MinusIcon className="size-4" />}
                    </button>
                  </TableCell>
                )
              })}
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </section>
  )
}

export function RolesPage() {
  const { data, isLoading } = useQuery({
    queryKey: ['roles'],
    queryFn: () => api.get<RoleMatrix>('/api/admin/roles/'),
  })

  const roles = useMemo(() => data?.roles ?? [], [data])
  const resources = data?.resources ?? []
  const actions = data?.actions ?? []

  return (
    <>
      <PageHeader
        title="Rôles"
        description="Ce que chaque rôle peut faire. Clique sur une case pour donner ou retirer un droit : il s'applique tout de suite, et le menu des personnes déjà connectées suit à leur prochaine connexion."
      />

      {isLoading && <Skeleton className="h-40" />}

      <div className="flex flex-col gap-6">
        {roles.map((role) => (
          <RoleCard key={`${role.code}:${role.permissions.join(',')}`} role={role} resources={resources} actions={actions} />
        ))}
      </div>
    </>
  )
}
