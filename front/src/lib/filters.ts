import type { Priority, Status } from '../api/types'
import { STATUSES } from './workflow'

export const PRIORITIES: readonly Priority[] = ['URGENT', 'HIGH', 'MEDIUM', 'LOW']
export const ORDERINGS = ['-created_at', 'created_at', '-updated_at', '-priority'] as const
export const PAGE_SIZE = 20

export type Ordering = (typeof ORDERINGS)[number]
export type Assigned = '' | 'me' | 'none'

export interface Filters {
  status: Status[]
  priority: Priority[]
  assigned: Assigned
  search: string
  ordering: Ordering
  page: number
}

const known = <T extends string>(values: string[], allowed: readonly T[]): T[] =>
  allowed.filter((value) => values.includes(value))

/** Les filtres vivent dans l'URL : une liste filtrée se partage et survit à un rechargement. */
export function readFilters(params: URLSearchParams): Filters {
  const assigned = params.get('assigned')
  return {
    status: known(params.getAll('status'), STATUSES),
    priority: known(params.getAll('priority'), PRIORITIES),
    assigned: assigned === 'me' || assigned === 'none' ? assigned : '',
    search: params.get('search') ?? '',
    ordering: known([params.get('ordering') ?? ''], ORDERINGS)[0] ?? '-created_at',
    page: Math.max(1, Math.trunc(Number(params.get('page'))) || 1),
  }
}

/** Applique des changements à l'URL. Tout nouveau filtre ramène à la première page. */
export function updateFilters(params: URLSearchParams, changes: Partial<Filters>): URLSearchParams {
  const next = new URLSearchParams(params)
  if (!('page' in changes)) next.delete('page')
  for (const [key, value] of Object.entries(changes)) {
    next.delete(key)
    for (const item of [value].flat()) if (item) next.append(key, String(item))
  }
  return next
}

/** Paramètres à envoyer à l'API. `userId` remplace « moi ». */
export function apiQuery(filters: Filters, userId: string) {
  return {
    ...(filters.status.length && { status: filters.status }),
    ...(filters.priority.length && { priority: filters.priority }),
    ...(filters.assigned === 'me' && { assigned_to: userId }),
    ...(filters.assigned === 'none' && { unassigned: true }),
    ...(filters.search && { search: filters.search }),
    ordering: [filters.ordering],
    page: filters.page,
  }
}
