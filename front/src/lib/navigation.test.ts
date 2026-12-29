import { expect, test } from 'vitest'
import { safeNext } from './navigation'

test.each([
  ['/invitations/abc', '/invitations/abc'],
  ['/organizations/acme/tickets?status=NEW', '/organizations/acme/tickets?status=NEW'],
  [null, '/'],
  ['https://pirate.example', '/'],
  ['//pirate.example', '/'],
  ['/\\pirate.example', '/'],
  ['/\t/pirate.example', '/'],
  ['javascript:alert(1)', '/'],
])('%s mène à %s', (next, expected) => {
  expect(safeNext(next)).toBe(expected)
})
