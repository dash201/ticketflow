import type { Priority, Role, Status, Ticket, User } from '../api/types'
import type { Ordering } from './filters'

export const STATUS_LABELS: Record<Status, string> = {
  NEW: 'Nouveau',
  OPEN: 'Ouvert',
  PENDING: 'En attente',
  RESOLVED: 'Résolu',
  CLOSED: 'Fermé',
}

export const PRIORITY_LABELS: Record<Priority, string> = {
  URGENT: 'Urgente',
  HIGH: 'Haute',
  MEDIUM: 'Moyenne',
  LOW: 'Basse',
}

export const ROLE_LABELS: Record<Role, string> = { ADMIN: 'Admin', AGENT: 'Agent', CLIENT: 'Client' }

export const ORDERING_LABELS: Record<Ordering, string> = {
  '-created_at': 'Plus récents',
  created_at: 'Plus anciens',
  '-updated_at': 'Dernière activité',
  '-priority': 'Plus urgents',
}

export const fullName = ({ first_name = '', last_name = '', email }: Omit<Partial<User>, 'email'> & { email: string }) =>
  `${first_name} ${last_name}`.trim() || email

/** La personne qui a créé le ticket : un membre, ou un client sans compte. */
export const requesterName = (ticket: Pick<Ticket, 'created_by' | 'guest_name'>): string =>
  ticket.created_by ? fullName(ticket.created_by) : ticket.guest_name

const dateTime = new Intl.DateTimeFormat('fr', { dateStyle: 'long', timeStyle: 'short' })
const day = new Intl.DateTimeFormat('fr', { dateStyle: 'medium' })
const relative = new Intl.RelativeTimeFormat('fr', { numeric: 'auto' })

export const formatDateTime = (iso: string): string => dateTime.format(new Date(iso))

/** « il y a 5 minutes », ou la date au-delà d'une semaine. */
export function formatAge(iso: string, now = Date.now()): string {
  const minutes = Math.round((new Date(iso).getTime() - now) / 60_000)
  if (Math.abs(minutes) < 1) return 'à l’instant'
  if (Math.abs(minutes) < 60) return relative.format(minutes, 'minute')
  if (Math.abs(minutes) < 24 * 60) return relative.format(Math.round(minutes / 60), 'hour')
  if (Math.abs(minutes) < 7 * 24 * 60) return relative.format(Math.round(minutes / 60 / 24), 'day')
  return day.format(new Date(iso))
}

/** Durée lisible : « moins d’une minute », « 45 min », « 5 h 30 », « 3 j ». */
export function formatHours(hours: number): string {
  const minutes = Math.round(hours * 60)
  if (minutes < 1) return 'moins d’une minute'
  if (minutes < 60) return `${minutes} min`
  if (hours >= 48) return `${Math.round(hours / 24)} j`
  const rest = minutes % 60
  return `${Math.floor(minutes / 60)} h${rest ? ` ${String(rest).padStart(2, '0')}` : ''}`
}
