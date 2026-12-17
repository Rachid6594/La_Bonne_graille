import { useQuery } from '@tanstack/react-query'
import {
  FlagIcon,
  LayoutDashboardIcon,
  LogOutIcon,
  MapIcon,
  MapPinIcon,
  MessageSquareIcon,
  PercentIcon,
  ShieldIcon,
  TagsIcon,
  UsersIcon,
} from 'lucide-react'
import { NavLink, Outlet, useLocation } from 'react-router'

import { LogoMark, Wordmark } from '@/components/logo'
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarHeader,
  SidebarInset,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarProvider,
  SidebarTrigger,
  useSidebar,
} from '@/components/ui/sidebar'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { api } from '@/lib/api'
import { useAuth } from '@/lib/auth'
import type { Dashboard } from '@/lib/types'
import { cn } from '@/lib/utils'

const NAV = [
  { to: '/', label: 'Tableau de bord', icon: LayoutDashboardIcon, end: true, perm: null as string | null },
  { to: '/carte', label: 'Carte', icon: MapIcon, end: false, perm: 'place.read' },
  { to: '/lieux', label: 'Lieux', icon: MapPinIcon, badge: (d: Dashboard) => d.places.PENDING, badgeLabel: 'à valider', perm: 'place.read' },
  { to: '/avis', label: 'Avis', icon: MessageSquareIcon, perm: 'review.read' },
  { to: '/signalements', label: 'Signalements', icon: FlagIcon, badge: (d: Dashboard) => d.open_reports, badgeLabel: 'ouverts', perm: 'report.read' },
  { to: '/categories', label: 'Catégories', icon: TagsIcon, perm: 'category.read' },
  { to: '/bons-plans', label: 'Bons plans', icon: PercentIcon, perm: 'offer.read' },
  { to: '/utilisateurs', label: 'Utilisateurs', icon: UsersIcon, perm: 'user.read' },
  { to: '/roles', label: 'Rôles', icon: ShieldIcon, perm: 'user.read' },
]

// Sur téléphone, le menu est un tiroir : il se referme quand on choisit une page.
function NavItems({ dashboard }: { dashboard: Dashboard | undefined }) {
  const location = useLocation()
  const { isMobile, setOpenMobile } = useSidebar()
  const { can } = useAuth()
  return (
    <SidebarMenu className="gap-1">
      {NAV.filter((item) => !item.perm || can(item.perm)).map((item) => {
        const active = item.end ? location.pathname === item.to : location.pathname.startsWith(item.to)
        const count = dashboard && item.badge ? item.badge(dashboard) : 0
        return (
          <SidebarMenuItem key={item.to}>
            <SidebarMenuButton
              isActive={active}
              onClick={() => isMobile && setOpenMobile(false)}
              render={<NavLink to={item.to} end={item.end} />}
              className={cn(
                'relative h-10 gap-3 px-3 text-[0.92rem] text-sidebar-foreground',
                'before:absolute before:inset-y-2 before:left-0 before:w-[3px] before:rounded-full before:bg-primary before:opacity-0 before:transition-opacity',
                'data-active:bg-sidebar-accent data-active:font-bold data-active:before:opacity-100 data-active:[&_svg]:text-primary',
              )}
            >
              <item.icon />
              <span>{item.label}</span>
              {count > 0 && item.badgeLabel && (
                <span
                  className="ml-auto rounded-full border-2 border-foreground bg-mil px-2 py-0.5 text-xs font-extrabold text-mil-foreground tabular-nums"
                  aria-label={`${count} ${item.badgeLabel}`}
                >
                  {count}
                </span>
              )}
            </SidebarMenuButton>
          </SidebarMenuItem>
        )
      })}
    </SidebarMenu>
  )
}

export function AppLayout() {
  const { user, logout } = useAuth()
  const location = useLocation()
  const isMap = location.pathname === '/carte' || location.pathname.startsWith('/carte/')
  // Compteurs « à traiter » dans le menu, rafraîchis toutes les minutes.
  const { data: dashboard } = useQuery({
    queryKey: ['dashboard'],
    queryFn: () => api.get<Dashboard>('/api/admin/dashboard/'),
    refetchInterval: 60_000,
  })
  const initial = user?.pseudo.charAt(0).toUpperCase() ?? '?'

  return (
    <SidebarProvider>
      <Sidebar className="border-r border-sidebar-border">
        <SidebarHeader className="px-4 pt-5 pb-4">
          <NavLink to="/" className="flex items-center gap-2.5 text-sidebar-foreground">
            <LogoMark />
            <span className="flex flex-col leading-tight">
              <Wordmark />
              <span className="text-xs text-muted-foreground">Modération</span>
            </span>
          </NavLink>
        </SidebarHeader>
        <SidebarContent className="px-2">
          <SidebarGroup>
            <SidebarGroupContent>
              <NavItems dashboard={dashboard} />
            </SidebarGroupContent>
          </SidebarGroup>
        </SidebarContent>
        <SidebarFooter className="gap-2 p-3">
          <div className="flex items-center gap-3 rounded-xl border border-sidebar-border bg-sidebar-accent px-3 py-2.5">
            <span className="grid size-9 shrink-0 place-items-center rounded-full bg-mil font-heading font-bold text-mil-foreground" aria-hidden="true">
              {initial}
            </span>
            <span className="flex min-w-0 flex-1 flex-col leading-tight">
              <span className="truncate text-sm font-semibold text-sidebar-foreground">{user?.pseudo}</span>
              <span className="text-xs text-muted-foreground">Super Admin</span>
            </span>
            <Tooltip>
              <TooltipTrigger
                render={
                  <button
                    type="button"
                    onClick={() => void logout()}
                    className="grid size-8 place-items-center rounded-md text-muted-foreground hover:bg-secondary hover:text-foreground focus-visible:ring-2 focus-visible:ring-sidebar-ring focus-visible:outline-none"
                    aria-label="Se déconnecter"
                  />
                }
              >
                <LogOutIcon className="size-4" />
              </TooltipTrigger>
              <TooltipContent>Se déconnecter</TooltipContent>
            </Tooltip>
          </div>
        </SidebarFooter>
      </Sidebar>
      <SidebarInset className={cn('flex min-w-0 flex-col bg-background', isMap ? 'h-svh' : 'min-h-svh')}>
        <header className="sticky top-0 z-10 flex h-14 shrink-0 items-center gap-3 border-b-[3px] border-foreground bg-[#FFAAC4] px-3 md:hidden">
          <SidebarTrigger />
          <LogoMark className="size-7" />
          <Wordmark className="text-base" />
        </header>
        <div
          className={
            isMap
              ? 'relative min-h-0 flex-1'
              : 'mx-auto flex w-full max-w-6xl flex-col gap-6 p-4 md:p-8'
          }
        >
          <Outlet />
        </div>
      </SidebarInset>
    </SidebarProvider>
  )
}
