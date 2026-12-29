import { defineConfig, devices } from '@playwright/test'

// Des ports à part : les tests ne touchent pas à un serveur de développement déjà lancé.
const API = 'http://localhost:8001'
const FRONT = 'http://localhost:5174'

export default defineConfig({
  testDir: 'e2e',
  forbidOnly: Boolean(process.env.CI),
  workers: 2,
  fullyParallel: true, // chaque parcours a ses propres comptes ou tickets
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
    {
      // La version compilée : Vite refuse un second serveur de développement pour le même projet.
      command: 'npx vite build --outDir node_modules/.e2e-dist && npx vite preview --outDir node_modules/.e2e-dist --port 5174 --strictPort',
      url: FRONT,
      env: { VITE_API_URL: API },
    },
  ],
})
