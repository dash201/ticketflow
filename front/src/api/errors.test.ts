import { expect, test } from 'vitest'
import { ApiError, errorMessage } from './errors'

test('les erreurs de champ sont rattachées à leur champ', () => {
  const error = new ApiError(400, { email: ['Adresse déjà prise.', 'Autre.'], password: ['Trop court.'] })
  expect(error.fields).toEqual({ email: 'Adresse déjà prise.', password: 'Trop court.' })
})

test.each([
  [{ detail: 'Réservé aux admins.' }, 'Réservé aux admins.'],
  [{ detail: ['Vous ne pouvez pas vous retirer vous-même.'] }, 'Vous ne pouvez pas vous retirer vous-même.'],
  [{ error: "Transition de 'NEW' vers 'CLOSED' non autorisée" }, "Transition de 'NEW' vers 'CLOSED' non autorisée"],
  [{ non_field_errors: ['Dates incohérentes.'] }, 'Dates incohérentes.'],
  [['Requête illisible.'], 'Requête illisible.'],
])('le message de l’API est repris : %j', (body, message) => {
  const error = new ApiError(400, body)
  expect(error.message).toBe(message)
  expect(error.fields).toEqual({})
})

test('une page d’erreur HTML ne s’affiche pas telle quelle', () => {
  expect(new ApiError(502, '<html>Bad gateway</html>').message).toBe(
    'Le serveur ne répond pas correctement. Réessayez dans un instant.',
  )
})

test('une panne réseau est expliquée', () => {
  expect(errorMessage(new TypeError('Failed to fetch'))).toBe(
    'Connexion au serveur impossible. Vérifiez votre réseau, puis réessayez.',
  )
})
