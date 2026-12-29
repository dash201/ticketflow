import { expect, test } from 'vitest'
import type { TimelineEntry } from '../api/types'
import { describeChange } from './timeline'

const alice = { id: 'a', email: 'alice@acme.fr', first_name: 'Alice', last_name: 'Martin' }
const names = new Map([['alice@acme.fr', 'Alice Martin'], ['karim@acme.fr', 'Karim']])
const entry = (values: Partial<TimelineEntry>): TimelineEntry => ({
  id: '1', type: 'status', author: alice, by_guest: false, created_at: '2026-01-01T00:00:00Z', ...values,
})

test.each<[Partial<TimelineEntry>, string]>([
  [{ old_value: 'NEW', new_value: 'OPEN' }, 'Alice Martin a changé le statut : Ouvert'],
  [{ author: null, old_value: 'RESOLVED', new_value: 'CLOSED' }, 'Statut changé automatiquement : Fermé'],
  [{ type: 'priority', old_value: 'LOW', new_value: 'URGENT' }, 'Alice Martin a changé la priorité : Urgente'],
  [{ type: 'assigned_to', new_value: 'karim@acme.fr' }, 'Alice Martin a assigné le ticket à Karim'],
  [{ type: 'assigned_to', new_value: 'alice@acme.fr' }, 'Alice Martin a pris le ticket'],
  [{ type: 'assigned_to', old_value: 'karim@acme.fr', new_value: null }, 'Alice Martin a retiré l’assignation'],
  [{ type: 'assigned_to', author: null, new_value: 'parti@acme.fr' }, 'Ticket assigné automatiquement à parti@acme.fr'],
])('%j', (values, sentence) => {
  expect(describeChange(entry(values), names)).toBe(sentence)
})

test('un client sans compte est désigné par le nom qu’il a donné', () => {
  const reopened = entry({ author: null, by_guest: true, old_value: 'RESOLVED', new_value: 'OPEN' })
  expect(describeChange(reopened, names, 'Zoé')).toBe('Zoé a changé le statut : Ouvert')
})
