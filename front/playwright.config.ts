import { defineConfig, devices } from '@playwright/test'

// Des ports à part : les tests ne touchent pas à un serveur de développement déjà lancé.
const API = 'http://localhost:8001'
const FRONT = 'http://localhost:5174'

export default defineConfig({
  testDir: 'e2e',
  forbidOnly: Boolean(process.env.CI),
  workers: 2,
  reporter: process.env.CI ? 'github' : 'list',
  use: {
    baseURL: FRONT,
    actionTimeout: 10_000,
    locale: 'fr-FR',
    trace: 'retain-on-failure',
    ...devices['Desktop Chrome'],
    // E2E_CHANNEL=msedge utilise le navigateur déjà installé, sans rien télécharger.
    channel: process.env.E2E_CHANNEL,
  },
  webServer: [
    { command: 'node e2e/backend.mjs', url: `${API}/api/schema/`, env: { FRONTEND_URL: FRONT }, timeout: 60_000 },
    { command: 'npx vite --port 5174', url: FRONT, env: { VITE_API_URL: API } },
  ],
})
