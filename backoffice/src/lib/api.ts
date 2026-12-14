/*
 * Client de l'API Django.
 * Jeton d'accès (30 min) en mémoire seulement. Le jeton de rafraîchissement est dans un cookie HttpOnly posé
 * par /api/admin/auth/ : ce code ne peut pas le lire, un script injecté non plus.
 * Sur une réponse 401, on rafraîchit une fois puis on rejoue la requête.
 */

// Simple indice qu'une session existe (pas un secret), pour ne pas appeler le serveur au premier passage.
const SESSION_KEY = 'graillemap.session'
// Ancien stockage du jeton de rafraîchissement : effacé s'il en reste un.
localStorage.removeItem('graillemap.refresh')

let accessToken: string | null = null
let refreshing: Promise<boolean> | null = null
let onSessionExpired: () => void = () => {}

export class ApiError extends Error {
  readonly status: number
  readonly data: unknown

  constructor(status: number, data: unknown) {
    super(errorMessage(data) ?? `Erreur ${status}`)
    this.status = status
    this.data = data
  }

  /** Message d'erreur d'un champ renvoyé par DRF ({"name": ["..."]}). */
  field(name: string): string | undefined {
    const value = (this.data as Record<string, unknown> | null)?.[name]
    return Array.isArray(value) ? String(value[0]) : typeof value === 'string' ? value : undefined
  }
}

function errorMessage(data: unknown): string | undefined {
  if (!data || typeof data !== 'object') return undefined
  const record = data as Record<string, unknown>
  if (typeof record.detail === 'string') return record.detail
  if (Array.isArray(record.non_field_errors)) return String(record.non_field_errors[0])
  const first = Object.entries(record)[0]
  if (first && Array.isArray(first[1])) return `${first[0]} : ${String(first[1][0])}`
  if (first && typeof first[1] === 'string') return first[1]
  return undefined
}

export function setAccessToken(access: string) {
  accessToken = access
  localStorage.setItem(SESSION_KEY, '1')
}

export function clearTokens() {
  accessToken = null
  localStorage.removeItem(SESSION_KEY)
}

export function hasSession(): boolean {
  return localStorage.getItem(SESSION_KEY) !== null
}

export function setSessionExpiredHandler(handler: () => void) {
  onSessionExpired = handler
}

function postRefresh(): Promise<Response> {
  return fetch('/api/admin/auth/refresh/', { method: 'POST', credentials: 'same-origin' })
}

/**
 * Demande un nouveau jeton d'accès (le cookie est renouvelé au passage). Un seul rafraîchissement à la fois.
 * Si un autre onglet vient de renouveler le cookie, le premier essai échoue : on réessaie une fois.
 */
export function refreshTokens(): Promise<boolean> {
  if (!hasSession()) return Promise.resolve(false)
  refreshing ??= postRefresh()
    .then((response) =>
      response.status === 401 ? new Promise<Response>((resolve) => setTimeout(() => resolve(postRefresh()), 400)) : response,
    )
    .then(async (response) => {
      if (!response.ok) {
        clearTokens()
        return false
      }
      const data = (await response.json()) as { access: string }
      setAccessToken(data.access)
      return true
    })
    .catch(() => false)
    .finally(() => {
      refreshing = null
    })
  return refreshing
}

type Query = Record<string, string | number | boolean | undefined | null>

function withQuery(path: string, query?: Query): string {
  if (!query) return path
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== null && value !== '') params.set(key, String(value))
  }
  const search = params.toString()
  return search ? `${path}?${search}` : path
}

async function request<T>(method: string, path: string, body?: unknown, retry = true): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json' }
  if (accessToken) headers.Authorization = `Bearer ${accessToken}`
  let payload: BodyInit | undefined
  if (body instanceof FormData) {
    payload = body
  } else if (body !== undefined) {
    headers['Content-Type'] = 'application/json'
    payload = JSON.stringify(body)
  }

  const response = await fetch(path, { method, headers, body: payload })

  // Les adresses de connexion répondent 401 pour de mauvais identifiants : rien à rafraîchir.
  if (response.status === 401 && retry && hasSession() && !path.startsWith('/api/admin/auth/')) {
    if (await refreshTokens()) return request<T>(method, path, body, false)
    onSessionExpired()
  }
  if (response.status === 204) return undefined as T

  const data: unknown = response.headers.get('content-type')?.includes('json')
    ? await response.json()
    : await response.text()
  if (!response.ok) throw new ApiError(response.status, data)
  return data as T
}

export const api = {
  get: <T>(path: string, query?: Query) => request<T>('GET', withQuery(path, query)),
  post: <T>(path: string, body?: unknown) => request<T>('POST', path, body ?? {}),
  put: <T>(path: string, body: unknown) => request<T>('PUT', path, body),
  patch: <T>(path: string, body: unknown) => request<T>('PATCH', path, body),
  delete: (path: string) => request<void>('DELETE', path),
  upload: <T>(path: string, file: File, field = 'image') => {
    const form = new FormData()
    form.append(field, file)
    return request<T>('POST', path, form)
  },
}
