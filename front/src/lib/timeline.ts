import type { Priority, Status, TicketDetail, TimelineEntry } from '../api/types'
import { fullName, PRIORITY_LABELS, STATUS_LABELS } from './labels'

/** L'historique désigne les agents par leur email : on retrouve leur nom parmi les personnes du ticket. */
export function namesByEmail(ticket: TicketDetail): Map<string, string> {
  const people = [ticket.created_by, ticket.assigned_to, ...ticket.timeline.map((entry) => entry.author)]
  return new Map(people.filter((person) => person !== null).map((person) => [person.email, fullName(person)]))
}

/** Nom de l'auteur, ou null si TicketFlow a agi seul. */
export function authorName(entry: TimelineEntry, names: Map<string, string>, guestName: string): string | null {
  if (entry.by_guest) return guestName
  return entry.author ? names.get(entry.author.email) ?? entry.author.email : null
}

export function describeStatus(who: string | null, status?: string | null): string {
  const label = STATUS_LABELS[status as Status]
  return who ? `${who} a changé le statut : ${label}` : `Statut changé automatiquement : ${label}`
}

/** Raconte un changement en une phrase. */
export function describeChange(entry: TimelineEntry, names: Map<string, string>, guestName = ''): string {
  const who = authorName(entry, names, guestName)
  const to = entry.new_value
  switch (entry.type) {
    case 'status':
      return describeStatus(who, to)
    case 'priority':
      return `${who ?? 'TicketFlow'} a changé la priorité : ${PRIORITY_LABELS[to as Priority]}`
    default: {
      if (!to) return `${who ?? 'TicketFlow'} a retiré l’assignation`
      const agent = names.get(to) ?? to
      if (!who) return `Ticket assigné automatiquement à ${agent}`
      return agent === who ? `${who} a pris le ticket` : `${who} a assigné le ticket à ${agent}`
    }
  }
}
