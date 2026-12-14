import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router'

import { AppLayout } from '@/components/app-layout'
import { Skeleton } from '@/components/ui/skeleton'
import { TooltipProvider } from '@/components/ui/tooltip'
import { ApiError } from '@/lib/api'
import { AuthProvider, useAuth } from '@/lib/auth'
import { CategoriesPage } from '@/pages/categories'
import { DashboardPage } from '@/pages/dashboard'
import { LoginPage } from '@/pages/login'
import { MapPage } from '@/pages/map'
import { OffersPage } from '@/pages/offers'
import { PlaceDetailPage } from '@/pages/place-detail'
import { ReviewDetailPage } from '@/pages/review-detail'
import { PlacesPage } from '@/pages/places'
import { ReportsPage } from '@/pages/reports'
import { ReviewsPage } from '@/pages/reviews'
import { RolesPage } from '@/pages/roles'
import { UsersPage } from '@/pages/users'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 15_000,
      // Inutile de réessayer une erreur 4xx (droits, introuvable...).
      retry: (count, error) => !(error instanceof ApiError && error.status < 500) && count < 2,
    },
  },
})

function RequireAdmin({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth()
  if (loading) {
    return (
      <div className="p-8">
        <Skeleton className="h-40" />
      </div>
    )
  }
  return user ? children : <Navigate to="/connexion" replace />
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <TooltipProvider>
          {/* En production le backoffice est servi sous /backoffice/ (voir vite.config.ts). */}
          <BrowserRouter basename={import.meta.env.BASE_URL}>
            <Routes>
              <Route path="/connexion" element={<LoginPage />} />
              <Route
                element={
                  <RequireAdmin>
                    <AppLayout />
                  </RequireAdmin>
                }
              >
                <Route index element={<DashboardPage />} />
                <Route path="carte" element={<MapPage />} />
                <Route path="lieux" element={<PlacesPage />} />
                <Route path="lieux/:id" element={<PlaceDetailPage />} />
                <Route path="avis" element={<ReviewsPage />} />
                <Route path="avis/:id" element={<ReviewDetailPage />} />
                <Route path="signalements" element={<ReportsPage />} />
                <Route path="categories" element={<CategoriesPage />} />
                <Route path="bons-plans" element={<OffersPage />} />
                <Route path="utilisateurs" element={<UsersPage />} />
                <Route path="roles" element={<RolesPage />} />
                <Route path="*" element={<Navigate to="/" replace />} />
              </Route>
            </Routes>
          </BrowserRouter>
        </TooltipProvider>
      </AuthProvider>
    </QueryClientProvider>
  )
}
