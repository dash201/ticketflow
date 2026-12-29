/** Tokens de l'utilisateur, partagés entre les onglets par localStorage. */
export interface Tokens {
  access: string
  refresh: string
}

const KEY = 'ticketflow.session'
const listeners = new Set<() => void>()

export function getTokens(): Tokens | null {
  const saved = localStorage.getItem(KEY)
  return saved ? (JSON.parse(saved) as Tokens) : null
}

export function setTokens(tokens: Tokens | null): void {
  if (tokens) localStorage.setItem(KEY, JSON.stringify({ access: tokens.access, refresh: tokens.refresh }))
  else localStorage.removeItem(KEY)
  listeners.forEach((listener) => listener())
}

export const isLoggedIn = (): boolean => localStorage.getItem(KEY) !== null

/** Prévient des connexions et déconnexions, y compris celles faites dans un autre onglet. */
export function subscribe(listener: () => void): () => void {
  listeners.add(listener)
  window.addEventListener('storage', listener)
  return () => {
    listeners.delete(listener)
    window.removeEventListener('storage', listener)
  }
}
