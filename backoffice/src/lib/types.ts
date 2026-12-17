// Types des réponses de l'API (voir /api/docs/ côté Django).

export type Role = 'USER' | 'SUPER_ADMIN'

export type PlaceStatus = 'PENDING' | 'PUBLISHED' | 'HIDDEN' | 'REJECTED' | 'CLOSED'
export type ReviewStatus = 'PUBLISHED' | 'HIDDEN'
export type ReportStatus = 'OPEN' | 'RESOLVED' | 'REJECTED'
export type OfferStatus = 'DRAFT' | 'PUBLISHED' | 'EXPIRED'
export type ReportReason = 'CLOSED' | 'WRONG_INFO' | 'INAPPROPRIATE' | 'SPAM' | 'OTHER'
export type ResolveAction = 'none' | 'hide_review' | 'hide_place' | 'close_place'

export interface Page<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

export interface PublicUser {
  id: string
  pseudo: string
  avatar_url: string | null
}

export interface Me extends PublicUser {
  email: string | null
  role: Role
  notifications_enabled: boolean
  providers: string[]
  has_password: boolean
  created_at: string
}

/** Connexion au backoffice : le jeton de rafraîchissement est dans un cookie HttpOnly, pas ici. */
export interface AdminAuthResponse {
  access: string
  user: Me
  /** Codes CRUD, ex. place.read, pour masquer les actions selon le rôle. */
  permissions: string[]
}


export interface AdminUser extends PublicUser {
  email: string | null
  role: Role
  is_active: boolean
  providers: string[]
  has_password: boolean
  created_at: string
  last_login: string | null
}

export interface CategoryLink {
  slug: string
  name: string
  icon_url: string
  color: string
  is_primary: boolean
}

export interface Photo {
  id: string
  image_url: string
  order: number
}

export interface AdminPlace {
  id: string
  slug: string
  name: string
  description: string
  latitude: number
  longitude: number
  address: string
  district: string
  city: string
  phone: string
  price_level: 1 | 2 | 3 | null
  price_label: string
  opening_hours: string
  status: PlaceStatus
  average_rating: number | null
  review_count: number
  primary_category: CategoryLink | null
  categories: CategoryLink[]
  photos: Photo[]
  cover_url: string | null
  web_url: string | null
  created_by: PublicUser | null
  open_report_count: number
  created_at: string
  updated_at: string
}

export interface PlaceSummary {
  id: string
  slug: string
  name: string
  status: PlaceStatus
}

export interface AdminReview {
  id: string
  place: PlaceSummary
  author: PublicUser
  rating: number
  comment: string
  photos: Photo[]
  status: ReviewStatus
  open_report_count: number
  created_at: string
}

// Signalement vu depuis la fiche de l'avis visé.
export interface TargetReport {
  id: string
  reason: ReportReason
  reason_label: string
  details: string
  status: ReportStatus
  reporter: PublicUser
  created_at: string
}

export interface AdminReviewDetail extends AdminReview {
  updated_at: string
  reports: TargetReport[]
}

export interface AdminReport {
  id: string
  reason: ReportReason
  reason_label: string
  details: string
  status: ReportStatus
  created_at: string
  reporter: PublicUser
  place: PlaceSummary | null
  review: {
    id: string
    author: PublicUser
    rating: number
    comment: string
    status: ReviewStatus
    created_at: string
  } | null
}

export interface AdminCategory {
  id: string
  slug: string
  name: string
  icon: string
  icon_url: string
  has_custom_icon: boolean
  color: string
  image_url: string | null
  place_count: number
  display_order: number
  is_active: boolean
  rating_unit: string
  rating_criteria: string[]
  rating_verdicts: string[]
}

export interface LibraryIcon {
  key: string
  label: string
  url: string
}

export interface MapAppearance {
  user_location_icon_url: string
  has_custom_user_location_icon: boolean
}

export interface AdminOffer {
  id: string
  title: string
  description: string
  discount_percent: number | null
  image_url: string | null
  starts_at: string
  ends_at: string
  status: OfferStatus
  place: PlaceSummary
  place_id: string
  place_url: string | null
}

export interface Dashboard {
  places: Record<PlaceStatus, number>
  reviews: Record<ReviewStatus, number>
  open_reports: number
  users: number
  new_users_7d: number
  new_places_7d: number
  new_reviews_7d: number
}
