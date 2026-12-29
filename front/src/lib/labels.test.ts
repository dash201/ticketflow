import { expect, test } from 'vitest'
import { formatAge, formatHours } from './labels'

test.each([
  [0.001, 'moins d’une minute'],
  [0.75, '45 min'],
  [5, '5 h'],
  [5.5, '5 h 30'],
  [1.999, '2 h'],
  [72, '3 j'],
])('%s heures', (hours, text) => {
  expect(formatHours(hours)).toBe(text)
})

test.each([
  ['2026-01-10T11:59:50Z', 'à l’instant'],
  ['2026-01-10T11:55:00Z', 'il y a 5 minutes'],
  ['2026-01-09T12:00:00Z', 'hier'],
  ['2025-12-01T12:00:00Z', '1 déc. 2025'],
])('%s', (date, text) => {
  expect(formatAge(date, Date.parse('2026-01-10T12:00:00Z'))).toBe(text)
})
