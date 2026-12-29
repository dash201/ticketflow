import { expect, test } from 'vitest'
import { apiQuery, readFilters, updateFilters } from './filters'

const params = (text: string) => new URLSearchParams(text)

test('les filtres de l’URL deviennent des paramètres de l’API', () => {
  const filters = readFilters(params('status=NEW&status=OPEN&priority=URGENT&assigned=me&search=facture&ordering=-priority&page=3'))
  expect(apiQuery(filters, 'moi')).toEqual({
    status: ['NEW', 'OPEN'], priority: ['URGENT'], assigned_to: 'moi',
    search: 'facture', ordering: ['-priority'], page: 3,
  })
})

test('les valeurs inconnues sont ignorées', () => {
  const filters = readFilters(params('status=PERDU&priority=&ordering=password&page=-2&assigned=tous'))
  expect(apiQuery(filters, 'moi')).toEqual({ ordering: ['-created_at'], page: 1 })
})

test('les tickets sans agent', () => {
  expect(apiQuery(readFilters(params('assigned=none')), 'moi')).toMatchObject({ unassigned: true })
})

test('changer un filtre ramène à la première page', () => {
  expect(updateFilters(params('status=NEW&page=4'), { priority: ['HIGH'] }).toString()).toBe('status=NEW&priority=HIGH')
  expect(updateFilters(params('status=NEW&page=4'), { page: 5 }).toString()).toBe('status=NEW&page=5')
  expect(updateFilters(params('status=NEW&search=a'), { status: [], search: '' }).toString()).toBe('')
})
