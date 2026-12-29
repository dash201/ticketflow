import {
  keepPreviousData, queryOptions, useMutation, useQuery, useQueryClient, type QueryClient,
} from '@tanstack/react-query'
import { apiQuery, type Filters } from '../lib/filters'
import { api, API_URL, sendWithSession, unwrap } from './client'
import { ApiError, readBody } from './errors'
import { getTokens, setTokens } from './session'
import type {
  Dashboard, GuestTicket, Invitation, InvitationRole, Membership, Organization, Priority, Role, Status, Ticket, TicketDetail, User,
} from './types'

const MAX = { page_size: 100 }

/** Données que d'autres modifient pendant qu'on les regarde : relues seules, sauf onglet caché. */
const LIVE = { staleTime: 0, refetchInterval: 5_000 }

// ─── Compte ──────────────────────────────────────────────
export function useLogin() {
  return useMutation({
    mutationFn: async (body: { email: string; password: string }) => {
      setTokens(await unwrap(api.POST('/api/v1/auth/login/', { body })))
    },
  })
}

export function useRegister() {
  return useMutation({
    mutationFn: async (body: { email: string; password: string; first_name: string; last_name: string }) => {
      setTokens(await unwrap(api.POST('/api/v1/auth/register/', { body })))
    },
  })
}

export function useLogout() {
  return useMutation({
    mutationFn: async () => {
      // On quitte la session locale même si l'API est injoignable.
      try {
        const refresh = getTokens()?.refresh
        if (refresh) await api.POST('/api/v1/auth/logout/', { body: { refresh } })
      } finally {
        setTokens(null)
      }
    },
  })
}

export const useForgotPassword = () =>
  useMutation({
    mutationFn: (email: string) => unwrap(api.POST('/api/v1/auth/password-reset/', { body: { email } })),
  })

export const useResetPassword = () =>
  useMutation({
    mutationFn: (body: { uid: string; token: string; new_password: string }) =>
      unwrap(api.POST('/api/v1/auth/password-reset/confirm/', { body })),
  })

export const useMe = () =>
  useQuery({
    queryKey: ['me'],
    queryFn: async () => (await unwrap(api.GET('/api/v1/auth/me/'))) as User,
    staleTime: Infinity,
  })

// ─── Organisations ───────────────────────────────────────
export const useOrganizations = () =>
  useQuery({
    queryKey: ['organizations'],
    queryFn: async () => {
      const page = await unwrap(api.GET('/api/v1/organizations/', { params: { query: MAX } }))
      return page.results as Organization[]
    },
  })

function useJoinOrganization<T>(mutationFn: (value: T) => Promise<unknown>) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: async (value: T) => (await mutationFn(value)) as Organization,
    onSuccess: () => client.invalidateQueries({ queryKey: ['organizations'] }),
  })
}

export const useCreateOrganization = () =>
  useJoinOrganization((name: string) => unwrap(api.POST('/api/v1/organizations/', { body: { name } })))

export function useUpdateOrganization(slug: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (body: { public_form: boolean }) =>
      unwrap(api.PATCH('/api/v1/organizations/{slug}/', { params: { path: { slug } }, body })),
    onSettled: () => client.invalidateQueries({ queryKey: ['organizations'] }),
  })
}

export const useAcceptInvitation = () =>
  useJoinOrganization((token: string) => unwrap(api.POST('/api/v1/invitations/accept/', { body: { token } })))

export const useMembers = (slug: string, { enabled = true } = {}) =>
  useQuery({
    queryKey: ['org', slug, 'members'],
    enabled,
    queryFn: async () => {
      const page = await unwrap(
        api.GET('/api/v1/organizations/{slug}/members/', { params: { path: { slug }, query: MAX } }),
      )
      return page.results as Membership[]
    },
  })

export const useInvitations = (slug: string) =>
  useQuery({
    queryKey: ['org', slug, 'invitations'],
    queryFn: async (): Promise<Invitation[]> => {
      const page = await unwrap(
        api.GET('/api/v1/organizations/{slug}/invitations/', { params: { path: { slug }, query: MAX } }),
      )
      return page.results
    },
  })

/** Une action sur l'équipe : les listes de membres et d'invitations sont relues ensuite. */
function useTeamAction<T>(slug: string, mutationFn: (value: T) => Promise<unknown>) {
  const client = useQueryClient()
  return useMutation({
    mutationFn,
    onSuccess: () =>
      Promise.all([
        client.invalidateQueries({ queryKey: ['org', slug, 'members'] }),
        client.invalidateQueries({ queryKey: ['org', slug, 'invitations'] }),
        client.invalidateQueries({ queryKey: ['organizations'] }), // son propre rôle a pu changer
      ]),
  })
}

export const useInvite = (slug: string) =>
  useTeamAction(slug, (body: { email: string; role: InvitationRole }) =>
    unwrap(api.POST('/api/v1/organizations/{slug}/invite/', { params: { path: { slug } }, body })),
  )

export const useCancelInvitation = (slug: string) =>
  useTeamAction(slug, (id: string) =>
    unwrap(api.DELETE('/api/v1/organizations/{slug}/invitations/{id}/', { params: { path: { slug, id } } })),
  )

export const useChangeRole = (slug: string) =>
  useTeamAction(slug, ({ id, role }: { id: string; role: Role }) =>
    unwrap(
      api.PATCH('/api/v1/organizations/{slug}/members/{id}/', { params: { path: { slug, id } }, body: { role } }),
    ),
  )

export const useRemoveMember = (slug: string) =>
  useTeamAction(slug, (id: string) =>
    unwrap(api.DELETE('/api/v1/organizations/{slug}/members/{id}/', { params: { path: { slug, id } } })),
  )

export const useDashboard = (slug: string) =>
  useQuery({
    queryKey: ['org', slug, 'dashboard'],
    queryFn: (): Promise<Dashboard> =>
      unwrap(api.GET('/api/v1/organizations/{slug}/dashboard/', { params: { path: { slug } } })),
  })

// ─── Tickets ─────────────────────────────────────────────
export const useTickets = (slug: string, filters: Filters, userId: string) =>
  useQuery({
    ...LIVE,
    queryKey: ['org', slug, 'tickets', filters],
    placeholderData: keepPreviousData, // l'ancienne page reste affichée pendant le chargement
    queryFn: async () => {
      const page = await unwrap(
        api.GET('/api/v1/organizations/{slug}/tickets/', {
          params: { path: { slug }, query: apiQuery(filters, userId) },
        }),
      )
      return { count: page.count, tickets: page.results as Ticket[] }
    },
  })

/** Télécharge les tickets filtrés. Un simple lien ne suffit pas : l'API exige le token. */
export const useExportTickets = (slug: string, filters: Filters, userId: string) =>
  useMutation({
    mutationFn: async () => {
      const query = new URLSearchParams()
      for (const [key, value] of Object.entries(apiQuery(filters, userId))) {
        if (key !== 'page') for (const item of [value].flat()) query.append(key, String(item))
      }
      const url = `${API_URL}/api/v1/organizations/${encodeURIComponent(slug)}/tickets/export/?${query}`
      const response = await sendWithSession(new Request(url))
      if (!response.ok) throw new ApiError(response.status, await readBody(response))
      const link = document.createElement('a')
      link.href = URL.createObjectURL(await response.blob())
      link.download = `tickets-${slug}.csv`
      link.click()
      setTimeout(() => URL.revokeObjectURL(link.href), 10_000)
    },
  })

const ticketOptions = (slug: string, number: number) =>
  queryOptions({
    queryKey: ['org', slug, 'ticket', number],
    queryFn: async () =>
      (await unwrap(
        api.GET('/api/v1/organizations/{slug}/tickets/{number}/', { params: { path: { slug, number } } }),
      )) as TicketDetail,
  })

export const useTicket = (slug: string, number: number) =>
  useQuery({ ...ticketOptions(slug, number), ...LIVE })

const refreshTickets = (client: QueryClient, slug: string) =>
  Promise.all(
    ['tickets', 'ticket', 'dashboard'].map((name) => client.invalidateQueries({ queryKey: ['org', slug, name] })),
  )

export function useCreateTicket(slug: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: async (body: { subject: string; description: string; priority: Priority }) =>
      (await unwrap(
        api.POST('/api/v1/organizations/{slug}/tickets/', { params: { path: { slug } }, body }),
      )) as Ticket,
    onSuccess: () => refreshTickets(client, slug),
  })
}

export type TicketAction =
  | { type: 'status'; status: Status }
  | { type: 'assign'; agent_id: string | null }
  | { type: 'priority'; priority: Priority }
  | { type: 'comment'; body: string; is_internal: boolean }

/** Toute action sur un ticket. L'historique change à chaque fois : le ticket est relu ensuite. */
export function useTicketAction(slug: string, number: number) {
  const client = useQueryClient()
  const params = { path: { slug, number } }
  return useMutation({
    mutationFn: async (action: TicketAction): Promise<unknown> => {
      switch (action.type) {
        case 'status':
          return unwrap(
            api.PATCH('/api/v1/organizations/{slug}/tickets/{number}/status/', { params, body: { status: action.status } }),
          )
        case 'assign':
          return unwrap(
            api.PATCH('/api/v1/organizations/{slug}/tickets/{number}/assign/', { params, body: { agent_id: action.agent_id } }),
          )
        case 'priority':
          return unwrap(
            api.PATCH('/api/v1/organizations/{slug}/tickets/{number}/', { params, body: { priority: action.priority } }),
          )
        case 'comment':
          return unwrap(
            api.POST('/api/v1/organizations/{slug}/tickets/{number}/comments/', {
              params, body: { body: action.body, is_internal: action.is_internal },
            }),
          )
      }
    },
    // Même après un refus : le ticket a pu être modifié par quelqu'un d'autre.
    onSettled: () => refreshTickets(client, slug),
  })
}

// ─── Sans compte ─────────────────────────────────────────
export const usePublicOrganization = (slug: string) =>
  useQuery({
    queryKey: ['public', slug],
    queryFn: () => unwrap(api.GET('/api/v1/public/organizations/{slug}/', { params: { path: { slug } } })),
  })

export const useSendRequest = (slug: string) =>
  useMutation({
    mutationFn: (body: { name: string; email: string; subject: string; description: string }) =>
      unwrap(api.POST('/api/v1/public/organizations/{slug}/tickets/', { params: { path: { slug } }, body })),
  })

const guestKey = (token: string) => ['guest', token]

export const useGuestTicket = (token: string) =>
  useQuery({
    ...LIVE,
    queryKey: guestKey(token),
    queryFn: (): Promise<GuestTicket> =>
      unwrap(api.GET('/api/v1/public/tickets/{token}/', { params: { path: { token } } })),
  })

/** Répond ou rouvre le ticket. L'API retourne le ticket à jour. */
export function useGuestAction(token: string) {
  const client = useQueryClient()
  const params = { path: { token } }
  return useMutation({
    mutationFn: (action: { type: 'comment'; body: string } | { type: 'status'; status: Status }): Promise<GuestTicket> =>
      action.type === 'comment'
        ? unwrap(api.POST('/api/v1/public/tickets/{token}/comments/', { params, body: { body: action.body } }))
        : unwrap(api.PATCH('/api/v1/public/tickets/{token}/status/', { params, body: { status: action.status } })),
    onSuccess: async (ticket) => {
      // Une relecture partie avant l'action ramènerait l'ancien état.
      await client.cancelQueries({ queryKey: guestKey(token) })
      client.setQueryData(guestKey(token), ticket)
    },
    onError: () => client.invalidateQueries({ queryKey: guestKey(token) }),
  })
}

export function useClaimTicket(token: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: () => unwrap(api.POST('/api/v1/public/tickets/{token}/claim/', { params: { path: { token } } })),
    onSuccess: () => client.invalidateQueries({ queryKey: ['organizations'] }),
  })
}
