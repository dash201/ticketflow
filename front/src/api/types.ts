import type { components } from './schema'

type Schemas = components['schemas']

// L'API envoie toujours tous les champs ; le schéma marque facultatifs ceux qui ont une valeur par défaut.
export type User = Required<Schemas['User']>
export type Organization = Required<Schemas['Organization']>
export type Membership = Schemas['Membership'] & { user: User }
export type Invitation = Schemas['Invitation']
export type Dashboard = Schemas['Dashboard']
export type Ticket = Required<Schemas['Ticket']>
export type TicketDetail = Required<Schemas['TicketDetail']>
export type TimelineEntry = Schemas['TimelineEntry']
export type GuestTicket = Schemas['GuestTicket']

export type Role = Schemas['RoleEnum']
export type InvitationRole = Schemas['InvitationRoleEnum']
export type Status = Schemas['TicketStatusEnum']
export type Priority = Schemas['PriorityEnum']
