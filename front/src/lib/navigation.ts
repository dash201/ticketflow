/** Page où revenir après la connexion. Refuse toute adresse qui sortirait du site. */
export function safeNext(next: string | null): string {
  if (!next?.startsWith('/')) return '/'
  const url = new URL(next, window.location.origin)
  return url.origin === window.location.origin ? url.pathname + url.search : '/'
}

const LAST_ORGANIZATION = 'ticketflow.organization'

export const rememberOrganization = (slug: string): void => localStorage.setItem(LAST_ORGANIZATION, slug)
export const lastOrganization = (): string | null => localStorage.getItem(LAST_ORGANIZATION)
