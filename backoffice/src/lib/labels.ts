import type { Tone } from '@/components/status-badge'
import type { OfferStatus, PlaceStatus, ReportStatus, ReviewStatus, Role } from '@/lib/types'

export const PLACE_STATUS: Record<PlaceStatus, { label: string; tone: Tone }> = {
  PENDING: { label: 'En attente', tone: 'pending' },
  PUBLISHED: { label: 'Publié', tone: 'success' },
  HIDDEN: { label: 'Masqué', tone: 'danger' },
  REJECTED: { label: 'Rejeté', tone: 'danger' },
  CLOSED: { label: 'Fermé', tone: 'neutral' },
}

export const REVIEW_STATUS: Record<ReviewStatus, { label: string; tone: Tone }> = {
  PUBLISHED: { label: 'Publié', tone: 'success' },
  HIDDEN: { label: 'Masqué', tone: 'danger' },
}

export const REPORT_STATUS: Record<ReportStatus, { label: string; tone: Tone }> = {
  OPEN: { label: 'Ouvert', tone: 'pending' },
  RESOLVED: { label: 'Traité', tone: 'success' },
  REJECTED: { label: 'Rejeté', tone: 'neutral' },
}

export const ROLE_LABEL: Record<Role, string> = {
  USER: 'Utilisateur',
  SUPER_ADMIN: 'Super Admin',
}

export const OFFER_STATUS: Record<OfferStatus, { label: string; tone: Tone }> = {
  DRAFT: { label: 'Brouillon', tone: 'neutral' },
  PUBLISHED: { label: 'Publié', tone: 'success' },
  EXPIRED: { label: 'Expiré', tone: 'danger' },
}


// « 1 lieu sélectionné », « 3 lieux sélectionnés ».
export function countLabel(count: number, one: string, many: string): string {
  return `${count} ${count > 1 ? many : one}`
}

const dateFormat = new Intl.DateTimeFormat('fr-FR', { dateStyle: 'medium', timeStyle: 'short' })

export function formatDate(value: string | null): string {
  return value ? dateFormat.format(new Date(value)) : 'Jamais'
}

const dayFormat = new Intl.DateTimeFormat('fr-FR', { dateStyle: 'medium' })

// Date seule, pour les colonnes des tableaux (l'heure complète reste au survol via title).
export function formatDay(value: string | null): string {
  return value ? dayFormat.format(new Date(value)) : 'Jamais'
}

const PROVIDER_LABEL: Record<string, string> = { EMAIL: 'Email', GOOGLE: 'Google', APPLE: 'Apple' }

// Moyens de connexion : « Email » dès qu'il y a un mot de passe (un compte créé par createsuperuser
// n'a pas d'identité EMAIL), puis Google et Apple.
export function loginMethods(account: { has_password: boolean; providers: string[] }): string {
  const providers = new Set(account.providers)
  if (account.has_password) providers.add('EMAIL')
  return ['EMAIL', 'GOOGLE', 'APPLE']
    .filter((provider) => providers.has(provider))
    .map((provider) => PROVIDER_LABEL[provider])
    .join(', ')
}

// Note moyenne au format français : 4,5
export function formatRating(value: number | null): string {
  return value == null ? '' : value.toLocaleString('fr-FR', { minimumFractionDigits: 1, maximumFractionDigits: 1 })
}

// Mots de la note, de 1 à 5 : les mêmes que le site (backend/apps/core/templatetags/graillemap.py).
export const RATING_WORDS = ['À éviter', 'Bof', 'Correct', 'Très bon', 'Ça graille\u00a0!']

export function ratingWord(value: number): string {
  return RATING_WORDS[Math.min(Math.max(Math.round(value), 1), 5) - 1]
}
