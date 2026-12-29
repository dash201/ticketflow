import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { expect, type Page } from '@playwright/test'

export const PASSWORD = 'Demo-ticketflow-2026' // mot de passe public des comptes de `manage.py seed`

export async function login(page: Page, email: string, password = PASSWORD) {
  await page.goto('/login')
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Mot de passe').fill(password)
  await page.getByRole('button', { name: 'Se connecter' }).click()
  await expect(page.getByRole('button', { name: 'Se déconnecter' })).toBeVisible()
}

export async function logout(page: Page) {
  await page.getByRole('button', { name: 'Se déconnecter' }).click()
  await expect(page.getByRole('heading', { name: 'Se connecter' })).toBeVisible()
}

/** Dernier lien envoyé à cette adresse, lu dans la console de l'API. */
export async function linkSentTo(email: string, path: string): Promise<string> {
  let link: string | undefined
  await expect(() => {
    const log = readFileSync(resolve(import.meta.dirname, '.data/emails.log'), 'utf8')
    // Un email coupe ses longues lignes par « = » et écrit le signe égal « =3D ».
    const mails = log.replace(/=\r?\n/g, '').replaceAll('=3D', '=').split(/^To: /m)
    const mail = mails.filter((item) => item.startsWith(email)).at(-1)
    link = mail?.match(new RegExp(`http://localhost:5174(${path}\\S+)`))?.[1]
    expect(link).toBeTruthy()
  }).toPass({ timeout: 5000 })
  return link as string
}
