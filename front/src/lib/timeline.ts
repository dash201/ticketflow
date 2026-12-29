import type { Priority, Status, TicketDetail, TimelineEntry } from '../api/types'
import { fullName, PRIORITY_LABELS, STATUS_LABELS } from './labels'

/** L'historique désigne les agents par leur email : on retrouve leur nom parmi les personnes du ticket. */
export function namesByEmail(ticket: TicketDetail): Map<string, string> {
  const people = [ticket.created_by, ticket.assigned_to, ...ticket.timeline.map((entry) => entry.author)]
  return new Map(people.filter((person) => person !== null).map((person) => [person.email, fullName(person)]))
}

/** Raconte un changement en une phrase. Sans auteur, c'est TicketFlow qui l'a fait. */
export function describeChange(entry: TimelineEntry, names: Map<string, string>): string {
  const who = entry.author ? names.get(entry.author.email) ?? entry.author.email : null
  const to = entry.new_value
  switch (entry.type) {
    case 'status': {
      const label = STATUS_LABELS[to as Status]
      return who ? `${who} a changé le statut : ${label}` : `Statut changé automatiquement : ${label}`
    }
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
