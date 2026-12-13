import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'

import { api, clearTokens, hasSession, refreshTokens, setAccessToken, setSessionExpiredHandler } from '@/lib/api'
import type { AdminAuthResponse, Me } from '@/lib/types'

interface AuthState {
  user: Me | null
  loading: boolean
  login: (email: string, password: string) => Promise<void>
  logout: () => Promise<void>
}

const AuthContext = createContext<AuthState | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<Me | null>(null)
  // Chargement seulement s'il y a une session à reprendre.
  const [loading, setLoading] = useState(hasSession)

  useEffect(() => {
    setSessionExpiredHandler(() => {
      clearTokens()
      setUser(null)
    })
    // Reprend la session si le cookie de rafraîchissement est encore valable.
    if (!hasSession()) return
    refreshTokens()
      .then((ok) => (ok ? api.get<Me>('/api/me/') : null))
      .then((me) => setUser(me && me.role === 'ADMIN' ? me : null))
      .catch(() => setUser(null))
      .finally(() => setLoading(false))
  }, [])

  // Le serveur refuse les comptes qui ne sont pas administrateurs (403 avec un message).
  const login = useCallback(async (email: string, password: string) => {
    const data = await api.post<AdminAuthResponse>('/api/admin/auth/login/', { email, password })
    setAccessToken(data.access)
    setUser(data.user)
  }, [])

  const logout = useCallback(async () => {
    await api.post('/api/admin/auth/logout/').catch(() => undefined)
    clearTokens()
    setUser(null)
  }, [])

  const value = useMemo(() => ({ user, loading, login, logout }), [user, loading, login, logout])
  return <AuthContext value={value}>{children}</AuthContext>
}

// oxlint-disable-next-line react/only-export-components
export function useAuth(): AuthState {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth doit être utilisé dans AuthProvider')
  return context
}
