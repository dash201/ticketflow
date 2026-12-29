import createClient from 'openapi-fetch'
import { ApiError, readBody } from './errors'
import type { paths } from './schema'
import { getTokens, setTokens, type Tokens } from './session'

export const API_URL: string = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'

function withToken(request: Request, tokens: Tokens): Request {
  request.headers.set('Authorization', `Bearer ${tokens.access}`)
  return request
}

/** Envoie une requête et, si le token d'accès a expiré, le renouvelle puis recommence une fois. */
export async function sendWithSession(request: Request): Promise<Response> {
  const tokens = getTokens()
  if (!tokens) return fetch(request)

  const retry = request.clone() // le contenu d'une requête ne peut être lu qu'une fois
  const response = await fetch(withToken(request, tokens))
  if (response.status !== 401) return response

  const renewed = await oneAtATime(() => renew(tokens))
  return renewed ? fetch(withToken(retry, renewed)) : response
}

async function renew(used: Tokens): Promise<Tokens | null> {
  const current = getTokens()
  // Une autre requête, ou un autre onglet, a déjà renouvelé ou fermé la session.
  if (!current || current.access !== used.access) return current

  const response = await fetch(`${API_URL}/api/v1/auth/refresh/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ refresh: current.refresh }),
  })
  if (response.status === 401) {
    setTokens(null)
    return null
  }
  const body = await readBody(response)
  if (!response.ok) throw new ApiError(response.status, body)
  if (!getTokens()) return null // déconnexion pendant l'attente
  setTokens(body as Tokens)
  return getTokens()
}

let queue: Promise<unknown> = Promise.resolve()

/** L'API n'accepte un refresh token qu'une fois : deux renouvellements simultanés déconnecteraient. */
function oneAtATime<T>(task: () => Promise<T>): Promise<T> {
  // Le verrou du navigateur vaut pour tous les onglets, mais n'existe qu'en HTTPS et sur localhost.
  if (navigator.locks) return navigator.locks.request('ticketflow-refresh', task) as Promise<T>
  const result = queue.then(task)
  queue = result.catch(() => undefined)
  return result
}

export const api = createClient<paths>({
  baseUrl: API_URL,
  fetch: sendWithSession,
  // Django attend ?status=NEW&status=OPEN
  querySerializer: { array: { style: 'form', explode: true } },
})

/** Attend une réponse de `api` et retourne ses données, ou lance une ApiError. */
export async function unwrap<T>(
  call: Promise<{ data?: T; error?: unknown; response: Response }>,
): Promise<T> {
  const { data, error, response } = await call
  if (!response.ok) throw new ApiError(response.status, error)
  return data as T
}
