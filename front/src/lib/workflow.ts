import type { Role, Status } from '../api/types'

export const STATUSES: readonly Status[] = ['NEW', 'OPEN', 'PENDING', 'RESOLVED', 'CLOSED']

const STAFF = ['AGENT', 'ADMIN'] as const

/**
 * Copie de back/apps/tickets/state_machine.py. L'API reste seule juge : ceci évite seulement
 * de proposer un changement qu'elle refuserait. AUTHOR : la personne qui a créé le ticket.
 */
const TRANSITIONS: Record<Status, Partial<Record<Status, readonly (Role | 'AUTHOR')[]>>> = {
  NEW: { OPEN: STAFF },
  OPEN: { PENDING: STAFF, RESOLVED: STAFF },
  PENDING: { OPEN: [...STAFF, 'AUTHOR'], RESOLVED: STAFF },
  RESOLVED: { OPEN: ['AUTHOR'], CLOSED: STAFF },
  CLOSED: { OPEN: ['ADMIN'] },
}

export function allowedTargets(status: Status, user: { role: Role; isAuthor: boolean }): Status[] {
  return STATUSES.filter((target) => {
    const allowed = TRANSITIONS[status][target]
    return allowed?.includes(user.role) || (user.isAuthor && allowed?.includes('AUTHOR'))
  })
}

/** Étapes par lesquelles le ticket est réellement passé, jusqu'à l'étape actuelle. */
export function visitedStatuses(
  current: Status,
  timeline: readonly { type: string; new_value?: string | null }[],
): Set<Status> {
  const seen = new Set(timeline.filter((entry) => entry.type === 'status').map((entry) => entry.new_value))
  const position = STATUSES.indexOf(current)
  return new Set(STATUSES.filter((status, i) => i === position || (i < position && seen.has(status))))
}
