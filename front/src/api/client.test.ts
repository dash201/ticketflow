import { beforeEach, expect, test, vi } from 'vitest'
import { sendWithSession } from './client'
import { getTokens, setTokens } from './session'

const URL = 'http://api.test/tickets/'
const reply = (status: number, body: unknown = {}) => new Response(JSON.stringify(body), { status })

/** Fausse API : n'accepte que `valid`, et chaque refresh token une seule fois. */
function fakeApi(valid: string) {
  const usedRefresh = new Set<string>()
  const calls = { refresh: 0, bodies: [] as string[] }
  vi.stubGlobal('fetch', async (input: Request | string, init?: RequestInit) => {
    const request = new Request(input, init)
    const body = await request.text()
    if (request.url.endsWith('/auth/refresh/')) {
      calls.refresh += 1
      const { refresh } = JSON.parse(body)
      if (refresh !== 'refresh-1' || usedRefresh.has(refresh)) return reply(401)
      usedRefresh.add(refresh)
      return reply(200, { access: valid, refresh: 'refresh-2' })
    }
    calls.bodies.push(body)
    return reply(request.headers.get('Authorization') === `Bearer ${valid}` ? 200 : 401)
  })
  return calls
}

beforeEach(() => localStorage.clear())

test('une session expirée est renouvelée et la requête renvoyée avec son contenu', async () => {
  setTokens({ access: 'périmé', refresh: 'refresh-1' })
  const calls = fakeApi('neuf')
  const response = await sendWithSession(new Request(URL, { method: 'POST', body: 'contenu' }))
  expect(response.status).toBe(200)
  expect(calls.bodies).toEqual(['contenu', 'contenu'])
  expect(getTokens()).toEqual({ access: 'neuf', refresh: 'refresh-2' })
})

test('plusieurs requêtes simultanées ne renouvellent la session qu’une fois', async () => {
  setTokens({ access: 'périmé', refresh: 'refresh-1' })
  const calls = fakeApi('neuf')
  const responses = await Promise.all([1, 2, 3].map(() => sendWithSession(new Request(URL))))
  expect(responses.map((response) => response.status)).toEqual([200, 200, 200])
  expect(calls.refresh).toBe(1)
})

test('un refresh token refusé ferme la session', async () => {
  setTokens({ access: 'périmé', refresh: 'révoqué' })
  fakeApi('neuf')
  expect((await sendWithSession(new Request(URL))).status).toBe(401)
  expect(getTokens()).toBeNull()
})

test('une panne pendant le renouvellement ne déconnecte pas', async () => {
  const tokens = { access: 'périmé', refresh: 'refresh-1' }
  setTokens(tokens)
  vi.stubGlobal('fetch', async (input: Request | string) =>
    reply(String(input instanceof Request ? input.url : input).endsWith('/refresh/') ? 503 : 401),
  )
  await expect(sendWithSession(new Request(URL))).rejects.toMatchObject({ status: 503 })
  expect(getTokens()).toEqual(tokens)
})

test('sans session, rien n’est renouvelé', async () => {
  const calls = fakeApi('neuf')
  expect((await sendWithSession(new Request(URL))).status).toBe(401)
  expect(calls.refresh).toBe(0)
})
