import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'

import { api, clearTokens, hasSession, refreshTokens, setAccessToken, setSessionExpiredHandler } from '@/lib/api'
import type { AdminAuthResponse, Me } from '@/lib/types'

interface AuthState {
  user: Me | null
  permissions: string[]
  loading: boolean
  login: (email: string, password: string) => Promise<void>
  logout: () => Promise<void>
  can: (code: string) => boolean
}

const AuthContext = createContext<AuthState | null>(null)

const PERMS_KEY = 'graillemap_admin_permissions'

function readStoredPermissions(): string[] {
  try {
    const raw = sessionStorage.getItem(PERMS_KEY)
    return raw ? (JSON.parse(raw) as string[]) : []
  } catch {
    return []
  }
}

function storePermissions(permissions: string[]) {
  sessionStorage.setItem(PERMS_KEY, JSON.stringify(permissions))
}

function clearStoredPermissions() {
  sessionStorage.removeItem(PERMS_KEY)
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<Me | null>(null)
  const [permissions, setPermissions] = useState<string[]>(readStoredPermissions)
  // Chargement seulement s'il y a une session à reprendre.
  const [loading, setLoading] = useState(hasSession)

  useEffect(() => {
    setSessionExpiredHandler(() => {
      clearTokens()
      clearStoredPermissions()
      setUser(null)
      setPermissions([])
    })
    // Reprend la session si le cookie de rafraîchissement est encore valable.
    if (!hasSession()) return
    refreshTokens()
      .then((ok) => (ok ? api.get<Me>('/api/me/') : null))
      .then((me) => {
        if (me && me.role === 'SUPER_ADMIN') {
          setUser(me)
          // Permissions déjà en sessionStorage ; SUPER_ADMIN a tout côté UI.
          if (!readStoredPermissions().length) {
            // Fallback si la page a été rechargée avant le login enrichi.
            setPermissions(['*'])
            storePermissions(['*'])
          }
        } else {
          setUser(null)
          setPermissions([])
          clearStoredPermissions()
        }
      })
      .catch(() => {
        setUser(null)
        setPermissions([])
      })
      .finally(() => setLoading(false))
  }, [])

  // Le serveur refuse les comptes sans accès backoffice (403 avec un message).
  const login = useCallback(async (email: string, password: string) => {
    const data = await api.post<AdminAuthResponse>('/api/admin/auth/login/', { email, password })
    setAccessToken(data.access)
    setUser(data.user)
    const perms = data.permissions?.length ? data.permissions : ['*']
    setPermissions(perms)
    storePermissions(perms)
  }, [])

  const logout = useCallback(async () => {
    await api.post('/api/admin/auth/logout/').catch(() => undefined)
    clearTokens()
    clearStoredPermissions()
    setUser(null)
    setPermissions([])
  }, [])

  const can = useCallback(
    (code: string) => permissions.includes('*') || permissions.includes(code),
    [permissions],
  )

  const value = useMemo(
    () => ({ user, permissions, loading, login, logout, can }),
    [user, permissions, loading, login, logout, can],
  )
  return <AuthContext value={value}>{children}</AuthContext>
}

// oxlint-disable-next-line react/only-export-components
export function useAuth(): AuthState {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth doit être utilisé dans AuthProvider')
  return context
}
