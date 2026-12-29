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

test('un client écrit sans compte, suit sa demande, puis crée un compte', async ({ page, browser }) => {
  const email = 'zoe@example.com'
  const line = page.getByRole('list', { name: 'Statut du ticket' })
  const conversation = page.getByRole('list', { name: 'Conversation' })

  await page.goto('/aide/acme')
  await page.getByLabel('Votre nom').fill('Zoé Martin')
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Sujet').fill('Colis perdu')
  await page.getByLabel('Votre demande').fill('Je n’ai rien reçu.')
  await page.getByRole('button', { name: 'Envoyer la demande' }).click()
  await expect(page.getByRole('heading', { name: 'Demande envoyée' })).toBeVisible()
  const link = await linkSentTo(email, '/suivi/')
  await page.goto(link)
  await expect(page.getByRole('heading', { name: 'Colis perdu' })).toBeVisible()
  await expect(line.getByRole('button')).toHaveCount(0)

  // L'agent travaille dans une autre session, pendant que le client garde son lien ouvert.
  const agent = await (await browser.newContext()).newPage()
  await login(agent, 'agent2@acme.example.com')
  await agent.getByRole('link', { name: 'Colis perdu' }).click()
  await expect(agent.getByText(email)).toBeVisible()
  const agentLine = agent.getByRole('list', { name: 'Statut du ticket' })
  await agentLine.getByRole('button', { name: 'Passer à Ouvert' }).click()
  await agent.getByLabel('Note interne').check()
  await agent.getByLabel('Note pour l’équipe').fill('Transporteur en retard.')
  await agent.getByRole('button', { name: 'Ajouter la note' }).click()
  await agent.getByLabel('Note interne').uncheck()
  await agent.getByLabel('Votre réponse').fill('Il arrive demain.')
  await agent.getByRole('button', { name: 'Répondre' }).click()
  await expect(agent.getByRole('list', { name: 'Conversation' })).toContainText('Il arrive demain.')
  await agentLine.getByRole('button', { name: 'Passer à Résolu' }).click()
  await expect(agentLine.locator('[aria-current=step]')).toHaveText('Résolu')
  await agent.context().close()

  await page.reload()
  await expect(conversation).toContainText('Il arrive demain.')
  await expect(conversation).not.toContainText('Transporteur en retard.')
  await line.getByRole('button', { name: 'Passer à Ouvert' }).click()
  await expect(line.locator('[aria-current=step]')).toHaveText('Ouvert')
  await page.getByLabel('Votre réponse').fill('Toujours rien.')
  await page.getByRole('button', { name: 'Répondre' }).click()
  await expect(conversation).toContainText('Toujours rien.')

  await page.getByRole('link', { name: 'Créer un compte' }).click()
  await page.getByLabel('Prénom').fill('Zoé')
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Mot de passe').fill('Un-mot-de-passe-42')
  await page.getByRole('button', { name: 'Créer un compte' }).click()
  await page.getByRole('button', { name: 'Ajouter mes demandes' }).click()
  await expect(page).toHaveURL(/\/organizations\/acme\/tickets\/\d+$/)
  await expect(conversation).toContainText('Toujours rien.')
  await page.goto(link)
  await expect(page.getByRole('heading', { name: 'Lien invalide' })).toBeVisible()
})

test('un admin ferme le formulaire public', async ({ page }) => {
  await login(page, 'admin@globex.example.com')
  await page.getByRole('link', { name: 'Membres' }).click()
  await page.getByRole('button', { name: 'Fermer le formulaire' }).click()
  await expect(page.getByRole('button', { name: 'Ouvrir le formulaire' })).toBeVisible()
  await page.goto('/aide/globex')
  await expect(page.getByRole('heading', { name: 'Formulaire indisponible' })).toBeVisible()
})

test('le texte écrit pendant un envoi n’est pas effacé', async ({ page }) => {
  await login(page, 'agent1@globex.example.com')
  await page.locator('tbody tr').first().getByRole('link').click()
  let release = () => {}
  const held = new Promise<void>((resolve) => { release = resolve })
  await page.route('**/comments/', async (route) => {
    await held
    await route.continue()
  })
  const reply = page.getByLabel('Votre réponse')
  await reply.fill('Premier message.')
  await page.getByRole('button', { name: 'Répondre' }).click()
  await reply.fill('Deuxième message.')
  release()
  await expect(page.getByRole('list', { name: 'Conversation' })).toContainText('Premier message.')
  await expect(page.getByRole('button', { name: 'Répondre' })).toBeEnabled()
  await expect(reply).toHaveValue('Deuxième message.')
})

test('une page ouverte suit les changements faits par les autres', async ({ page, browser }) => {
  const email = 'lea@example.com'
  await page.goto('/aide/acme')
  await page.getByLabel('Votre nom').fill('Léa Petit')
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Sujet').fill('Suivi en direct')
  await page.getByLabel('Votre demande').fill('Où en est ma commande ?')
  await page.getByRole('button', { name: 'Envoyer la demande' }).click()
  await expect(page.getByRole('heading', { name: 'Demande envoyée' })).toBeVisible()
  await page.goto(await linkSentTo(email, '/suivi/'))

  const context = await browser.newContext()
  const agent = await context.newPage()
  await login(agent, 'agent2@acme.example.com')
  const colleague = await context.newPage() // la liste, dans un autre onglet
  await colleague.goto('/organizations/acme/tickets')
  const row = colleague.locator('tbody tr', { hasText: 'Suivi en direct' })
  await expect(row).toContainText('Nouveau')

  await agent.getByRole('link', { name: 'Suivi en direct' }).click()
  await agent.getByRole('button', { name: 'Passer à Ouvert' }).click()
  const current = (tab: typeof page) => tab.getByRole('list', { name: 'Statut du ticket' }).locator('[aria-current=step]')
  await expect(current(page)).toHaveText('Ouvert', { timeout: 10_000 })
  await expect(row).toContainText('Ouvert', { timeout: 10_000 })

  await page.getByLabel('Votre réponse').fill('Merci !')
  await page.getByRole('button', { name: 'Répondre' }).click()
  await expect(agent.getByRole('list', { name: 'Conversation' })).toContainText('Merci !', { timeout: 10_000 })
  await context.close()
})

test('le nouveau statut s’affiche dès le clic, et revient en arrière si l’API refuse', async ({ page }) => {
  await login(page, 'admin@globex.example.com')
  await page.goto('/organizations/globex/tickets?status=OPEN')
  await page.locator('tbody tr').first().getByRole('link').click()
  const current = page.getByRole('list', { name: 'Statut du ticket' }).locator('[aria-current=step]')
  await expect(current).toHaveText('Ouvert')
  let release = () => {}
  const held = new Promise<void>((resolve) => { release = resolve })
  await page.route('**/status/', async (route) => {
    await held
    await route.fulfill({ status: 400, json: { detail: 'Changement refusé.' }, headers: { 'Access-Control-Allow-Origin': '*' } })
  })
  await page.getByRole('button', { name: 'Passer à Résolu' }).click()
  await expect(current).toHaveText('Résolu')
  release()
  await expect(page.getByRole('alert')).toContainText('Changement refusé.')
  await expect(current).toHaveText('Ouvert')
})
