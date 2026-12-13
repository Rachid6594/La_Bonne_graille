import { useQuery } from '@tanstack/react-query'
import {
  ExternalLinkIcon,
  FlagIcon,
  LayoutDashboardIcon,
  LogOutIcon,
  MapPinIcon,
  MessageSquareIcon,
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

// En développement, le site public tourne à part (runserver sur le port 8000).
const SITE_URL = import.meta.env.DEV ? 'http://localhost:8000/' : '/'

const NAV = [
  { to: '/', label: 'Tableau de bord', icon: LayoutDashboardIcon, end: true },
  { to: '/lieux', label: 'Lieux', icon: MapPinIcon, badge: (d: Dashboard) => d.places.PENDING, badgeLabel: 'à valider' },
  { to: '/avis', label: 'Avis', icon: MessageSquareIcon },
  { to: '/signalements', label: 'Signalements', icon: FlagIcon, badge: (d: Dashboard) => d.open_reports, badgeLabel: 'ouverts' },
  { to: '/categories', label: 'Catégories', icon: TagsIcon },
  { to: '/utilisateurs', label: 'Utilisateurs', icon: UsersIcon },
]

// Sur téléphone, le menu est un tiroir : il se referme quand on choisit une page.
function NavItems({ dashboard }: { dashboard: Dashboard | undefined }) {
  const location = useLocation()
  const { isMobile, setOpenMobile } = useSidebar()
  return (
    <SidebarMenu className="gap-1">
      {NAV.map((item) => {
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
                'data-active:font-semibold data-active:before:opacity-100 data-active:[&_svg]:text-primary',
              )}
            >
              <item.icon />
              <span>{item.label}</span>
              {count > 0 && (
                <span
                  className="ml-auto rounded-full bg-mil px-2 py-0.5 text-xs font-bold text-mil-foreground tabular-nums"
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
  // Compteurs « à traiter » dans le menu, rafraîchis toutes les minutes.
  const { data: dashboard } = useQuery({
    queryKey: ['dashboard'],
    queryFn: () => api.get<Dashboard>('/api/admin/dashboard/'),
    refetchInterval: 60_000,
  })
  const initial = user?.pseudo.charAt(0).toUpperCase() ?? '?'

  return (
    <SidebarProvider>
      <Sidebar className="border-r-0">
        <SidebarHeader className="px-4 pt-5 pb-4">
          <NavLink to="/" className="flex items-center gap-2.5 text-white">
            <LogoMark />
            <span className="flex flex-col leading-tight">
              <Wordmark />
              <span className="text-xs text-sidebar-foreground/70">Modération</span>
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
          <SidebarMenu>
            <SidebarMenuItem>
              <SidebarMenuButton
                render={<a href={SITE_URL} target="_blank" rel="noopener" />}
                className="h-9 gap-3 px-3 text-sidebar-foreground/80"
              >
                <ExternalLinkIcon />
                <span>Voir le site</span>
              </SidebarMenuButton>
            </SidebarMenuItem>
          </SidebarMenu>
          <div className="flex items-center gap-3 rounded-lg bg-sidebar-accent px-3 py-2.5">
            <span className="grid size-9 shrink-0 place-items-center rounded-full bg-primary font-heading font-bold text-white" aria-hidden="true">
              {initial}
            </span>
            <span className="flex min-w-0 flex-1 flex-col leading-tight">
              <span className="truncate text-sm font-semibold text-white">{user?.pseudo}</span>
              <span className="text-xs text-sidebar-foreground/70">Administrateur</span>
            </span>
            <Tooltip>
              <TooltipTrigger
                render={
                  <button
                    type="button"
                    onClick={() => void logout()}
                    className="grid size-8 place-items-center rounded-md text-sidebar-foreground hover:bg-white/10 hover:text-white focus-visible:ring-2 focus-visible:ring-sidebar-ring focus-visible:outline-none"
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
      <SidebarInset className="min-w-0 bg-background">
        <header className="sticky top-0 z-10 flex h-14 items-center gap-3 bg-sidebar px-3 text-white md:hidden">
          <SidebarTrigger className="text-white hover:bg-white/10 hover:text-white" />
          <LogoMark className="size-7" />
          <Wordmark className="text-base" />
        </header>
        <div className="mx-auto flex w-full max-w-6xl flex-col gap-6 p-4 md:p-8">
          <Outlet />
        </div>
      </SidebarInset>
    </SidebarProvider>
  )
}
