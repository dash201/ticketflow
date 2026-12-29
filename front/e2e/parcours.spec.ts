import { readFileSync } from 'node:fs'
import { expect, test } from '@playwright/test'
import { linkSentTo, login, logout } from './helpers'

test('un ticket, de la demande du client à sa réouverture', async ({ page }) => {
  const line = page.getByRole('list', { name: 'Statut du ticket' })
  const conversation = page.getByRole('list', { name: 'Conversation' })

  await login(page, 'client1@acme.example.com')
  await page.getByRole('link', { name: 'Créer un ticket' }).click()
  await page.getByLabel('Sujet').fill('Facture introuvable')
  await page.getByLabel('Description').fill('Le bouton ne réagit pas.\n<b>Même après rechargement.</b>')
  await page.getByLabel('Priorité').selectOption('Haute')
  await page.getByRole('button', { name: 'Créer le ticket' }).click()
  await expect(page.getByRole('heading', { name: 'Facture introuvable' })).toBeVisible()
  await expect(conversation).toContainText('<b>Même après rechargement.</b>') // affiché, jamais interprété
  await expect(line.getByRole('button')).toHaveCount(0) // un client ne change pas un nouveau ticket
  await expect(page.getByLabel('Note interne')).toHaveCount(0)
  const url = page.url()
  await logout(page)

  await login(page, 'agent1@acme.example.com')
  await page.goto(url)
  await line.getByRole('button', { name: 'Passer à Ouvert' }).click()
  await expect(line.locator('[aria-current=step]')).toHaveText('Ouvert')
  await page.getByLabel('Note interne').check()
  await page.getByLabel('Note pour l’équipe').fill('Voir avec la comptabilité.')
  await page.getByRole('button', { name: 'Ajouter la note' }).click()
  await expect(conversation).toContainText('Voir avec la comptabilité.')
  await page.getByLabel('Note interne').uncheck()
  await page.getByLabel('Votre réponse').fill('C’est corrigé.')
  await page.getByRole('button', { name: 'Répondre' }).click()
  await expect(conversation).toContainText('C’est corrigé.')
  await line.getByRole('button', { name: 'Passer à Résolu' }).click()
  await expect(line.locator('[aria-current=step]')).toHaveText('Résolu')
  await logout(page)

  await login(page, 'client1@acme.example.com')
  await page.goto(url)
  await expect(conversation).toContainText('C’est corrigé.')
  await expect(conversation).not.toContainText('Voir avec la comptabilité.')
  await line.getByRole('button', { name: 'Passer à Ouvert' }).click()
  await expect(line.locator('[aria-current=step]')).toHaveText('Ouvert')
})

test('une invitation reçue par email mène dans l’organisation', async ({ page }) => {
  const email = 'nouvelle@example.com'
  await login(page, 'admin@globex.example.com')
  await page.getByRole('link', { name: 'Membres' }).click()
  await page.getByLabel('Email').fill(email)
  await page.getByRole('button', { name: 'Envoyer l’invitation' }).click()
  await expect(page.getByText(`Invitation envoyée à ${email}`)).toBeVisible()
  await expect(page.getByLabel('Email')).toHaveValue('')
  await logout(page)

  await page.goto(await linkSentTo(email, '/invitations/'))
  await page.getByRole('link', { name: 'Créer un compte' }).click()
  await page.getByLabel('Prénom').fill('Nadia')
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Mot de passe').fill('12345678')
  await page.getByRole('button', { name: 'Créer un compte' }).click()
  await expect(page.getByLabel('Mot de passe')).toHaveAttribute('aria-invalid', 'true')
  await page.getByLabel('Mot de passe').fill('Un-mot-de-passe-42')
  await page.getByRole('button', { name: 'Créer un compte' }).click()
  await page.getByRole('button', { name: 'Accepter l’invitation' }).click()
  await expect(page.getByRole('heading', { name: 'Tickets' })).toBeVisible()
  await expect(page.getByLabel('Organisation', { exact: true })).toHaveValue('globex')
})

test('un mot de passe oublié se change avec le lien reçu', async ({ page }) => {
  const email = 'client2@globex.example.com'
  await page.goto('/forgot-password')
  await page.getByLabel('Email').fill(email)
  await page.getByRole('button', { name: 'Recevoir le lien' }).click()
  await expect(page.getByRole('status')).toContainText('un email')
  await page.goto(await linkSentTo(email, '/reset-password/'))
  await page.getByLabel('Nouveau mot de passe').fill('Un-autre-mot-de-passe-42')
  await page.getByRole('button', { name: 'Changer le mot de passe' }).click()
  await expect(page.getByRole('heading', { name: 'Mot de passe modifié' })).toBeVisible()
  await login(page, email, 'Un-autre-mot-de-passe-42')
})

test('les filtres restent dans l’adresse et s’appliquent à l’export', async ({ page }) => {
  await login(page, 'agent1@globex.example.com')
  await page.getByRole('group', { name: 'Statuts' }).getByRole('button', { name: 'Résolu' }).click()
  await expect(page).toHaveURL(/status=RESOLVED/)
  const rows = page.locator('tbody tr')
  await expect(rows.first()).toContainText('Résolu')
  const count = await rows.count()
  await page.reload()
  await expect(rows).toHaveCount(count)

  const download = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Exporter en CSV' }).click()
  const lines = readFileSync(await (await download).path(), 'utf8').trim().split('\n')
  expect(lines).toHaveLength(count + 1) // avec les titres des colonnes

  await page.getByLabel('Rechercher').fill('introuvable-xyz')
  await expect(page.getByText('Aucun ticket ne correspond à ces filtres')).toBeVisible()
  await page.getByRole('button', { name: 'Effacer les filtres' }).click()
  await expect(page.getByLabel('Rechercher')).toHaveValue('')
  await expect(rows.nth(count)).toBeVisible()
})

test('une session dont le token a expiré continue sans reconnexion', async ({ page }) => {
  await login(page, 'agent2@acme.example.com')
  await page.evaluate(() => {
    const tokens = JSON.parse(localStorage.getItem('ticketflow.session') ?? '{}')
    localStorage.setItem('ticketflow.session', JSON.stringify({ ...tokens, access: 'expiré' }))
  })
  await page.reload()
  await expect(page.locator('tbody tr').first()).toBeVisible()
})

test('les pages d’admin et les autres organisations restent fermées', async ({ page }) => {
  await page.goto('/organizations/acme/dashboard')
  await expect(page).toHaveURL(/\/login\?next=/)
  await page.getByLabel('Email').fill('client2@acme.example.com')
  await page.getByLabel('Mot de passe').fill('Demo-ticketflow-2026')
  await page.getByRole('button', { name: 'Se connecter' }).click()
  await expect(page.getByRole('heading', { name: 'Page réservée aux admins' })).toBeVisible()
  await page.goto('/organizations/globex/tickets')
  await expect(page.getByRole('heading', { name: 'Organisation introuvable' })).toBeVisible()
})
