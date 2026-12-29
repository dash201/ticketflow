import { expect, test } from 'vitest'
import { allowedTargets, visitedStatuses } from './workflow'

test.each([
  ['NEW', 'AGENT', false, ['OPEN']],
  ['OPEN', 'AGENT', false, ['PENDING', 'RESOLVED']],
  ['OPEN', 'CLIENT', true, []],
  ['PENDING', 'CLIENT', true, ['OPEN']],
  ['PENDING', 'CLIENT', false, []],
  ['RESOLVED', 'CLIENT', true, ['OPEN']],
  ['RESOLVED', 'AGENT', false, ['CLOSED']],
  ['RESOLVED', 'ADMIN', true, ['OPEN', 'CLOSED']],
  ['CLOSED', 'AGENT', true, []],
  ['CLOSED', 'ADMIN', false, ['OPEN']],
] as const)('%s, rôle %s, auteur : %s', (status, role, isAuthor, expected) => {
  expect(allowedTargets(status, { role, isAuthor })).toEqual(expected)
})

test('un ticket résolu directement n’est jamais passé en attente', () => {
  const timeline = [
    { type: 'status', old_value: null, new_value: 'NEW' },
    { type: 'status', old_value: 'NEW', new_value: 'OPEN' },
    { type: 'priority', old_value: 'LOW', new_value: 'HIGH' },
    { type: 'status', old_value: 'OPEN', new_value: 'RESOLVED' },
  ]
  expect([...visitedStatuses('RESOLVED', timeline)]).toEqual(['NEW', 'OPEN', 'RESOLVED'])
})

test('un ticket rouvert n’affiche plus les étapes suivantes comme passées', () => {
  const timeline = [
    { type: 'status', old_value: null, new_value: 'NEW' },
    { type: 'status', old_value: 'NEW', new_value: 'OPEN' },
    { type: 'status', old_value: 'OPEN', new_value: 'RESOLVED' },
    { type: 'status', old_value: 'RESOLVED', new_value: 'OPEN' },
  ]
  expect([...visitedStatuses('OPEN', timeline)]).toEqual(['NEW', 'OPEN'])
})
