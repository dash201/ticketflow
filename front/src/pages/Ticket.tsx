import { useState } from 'react'
import { Link, useParams } from 'react-router'
import { useMembers, useTicket, useTicketAction } from '../api/queries'
import type { Priority, TicketDetail, TimelineEntry } from '../api/types'
import { useOrganization } from '../components/Layout'
import { StatusLine } from '../components/Status'
import { Button, Empty, ErrorNotice, Loading, SelectField } from '../components/ui'
import { ApiError } from '../api/errors'
import { PRIORITIES } from '../lib/filters'
import { formatDateTime, fullName, PRIORITY_LABELS } from '../lib/labels'
import { describeChange, namesByEmail } from '../lib/timeline'
import { allowedTargets, visitedStatuses } from '../lib/workflow'
import styles from './Ticket.module.css'

type Action = ReturnType<typeof useTicketAction>

export function TicketPage() {
  const { organization, user } = useOrganization()
  const number = Number(useParams().number)
  const { data: ticket, error } = useTicket(organization.slug, number)
  const action = useTicketAction(organization.slug, number)
  const back = <p><Link to={`/organizations/${organization.slug}/tickets`}>Retour aux tickets</Link></p>

  if (error instanceof ApiError && [400, 404].includes(error.status)) {
    return <Empty title="Ticket introuvable"><p>Il a été supprimé, ou vous n’y avez pas accès.</p>{back}</Empty>
  }
  if (!ticket) return error ? <ErrorNotice error={error} /> : <Loading />

  return (
    <article>
      <title>{`${ticket.reference} ${ticket.subject} | TicketFlow`}</title>
      <header className={styles.head}>
        {back}
        <p className={styles.reference}>{ticket.reference}</p>
        <h1>{ticket.subject}</h1>
      </header>
      <StatusLine
        status={ticket.status}
        visited={visitedStatuses(ticket.status, ticket.timeline)}
        targets={allowedTargets(ticket.status, {
          role: organization.role, isAuthor: ticket.created_by.id === user.id,
        })}
        disabled={action.isPending}
        onChange={(status) => action.mutate({ type: 'status', status })}
      />
      <div className={styles.columns}>
        <div>
          {action.variables?.type !== 'comment' && <ErrorNotice error={action.error} />}
          <Timeline ticket={ticket} />
          <Composer action={action} />
        </div>
        <Details ticket={ticket} action={action} />
      </div>
    </article>
  )
}

function Timeline({ ticket }: { ticket: TicketDetail }) {
  const names = namesByEmail(ticket)
  // La demande, affichée en premier, dit déjà qui a créé le ticket et quand.
  const entries = ticket.timeline.filter((entry) => !(entry.type === 'status' && !entry.old_value))
  return (
    <ol className={styles.timeline} aria-label="Conversation">
      <li className={styles.message}>
        <MessageHeader name={fullName(ticket.created_by)} date={ticket.created_at} />
        <p>{ticket.description}</p>
      </li>
      {entries.map((entry) => entry.type === 'comment' ? (
        <li key={entry.id} className={`${styles.message} ${entry.is_internal ? styles.internal : ''}`}>
          <MessageHeader name={authorName(entry, names)} date={entry.created_at} internal={entry.is_internal} />
          <p>{entry.body}</p>
        </li>
      ) : (
        <li key={entry.id} className={styles.event} title={formatDateTime(entry.created_at)}>
          {describeChange(entry, names)}
        </li>
      ))}
    </ol>
  )
}

const authorName = (entry: TimelineEntry, names: Map<string, string>) =>
  entry.author ? names.get(entry.author.email) ?? entry.author.email : 'TicketFlow'

function MessageHeader({ name, date, internal }: { name: string; date: string; internal?: boolean }) {
  return (
    <header>
      <strong>{name}</strong>
      <time dateTime={date}>{formatDateTime(date)}</time>
      {internal && <span>Note interne, invisible pour le client</span>}
    </header>
  )
}

function Composer({ action }: { action: Action }) {
  const { isStaff } = useOrganization()
  const [body, setBody] = useState('')
  const [internal, setInternal] = useState(false)
  const failed = action.variables?.type === 'comment' && action.error

  return (
    <form
      className={`${styles.composer} ${internal ? styles.note : ''}`}
      onSubmit={(event) => {
        event.preventDefault()
        action.mutate({ type: 'comment', body, is_internal: internal }, { onSuccess: () => setBody('') })
      }}
    >
      <label htmlFor="reply">{internal ? 'Note pour l’équipe' : 'Votre réponse'}</label>
      <textarea id="reply" value={body} required onChange={(event) => setBody(event.target.value)} />
      {failed && <ErrorNotice error={failed} />}
      <div className={styles.actions}>
        {isStaff && (
          <label className={styles.check}>
            <input type="checkbox" checked={internal} onChange={(event) => setInternal(event.target.checked)} />
            Note interne
          </label>
        )}
        <Button type="submit" disabled={action.isPending}>{internal ? 'Ajouter la note' : 'Répondre'}</Button>
      </div>
    </form>
  )
}

function Details({ ticket, action }: { ticket: TicketDetail; action: Action }) {
  const { organization, user, isStaff } = useOrganization()
  const canEdit = organization.role === 'ADMIN' || [ticket.created_by.id, ticket.assigned_to?.id].includes(user.id)
  return (
    <aside className={styles.side} aria-label="Informations">
      {isStaff && <Assignee ticket={ticket} action={action} />}
      {canEdit && (
        <SelectField
          label="Priorité" name="priority" value={ticket.priority} disabled={action.isPending}
          onChange={(event) => action.mutate({ type: 'priority', priority: event.target.value as Priority })}
        >
          {PRIORITIES.map((priority) => <option key={priority} value={priority}>{PRIORITY_LABELS[priority]}</option>)}
        </SelectField>
      )}
      <dl>
        {!canEdit && <Detail label="Priorité">{PRIORITY_LABELS[ticket.priority]}</Detail>}
        {!isStaff && <Detail label="Assigné à">{ticket.assigned_to ? fullName(ticket.assigned_to) : 'Personne pour l’instant'}</Detail>}
        <Detail label="Demandé par">{fullName(ticket.created_by)}</Detail>
        <Detail label="Créé le">{formatDateTime(ticket.created_at)}</Detail>
        {ticket.resolved_at && <Detail label="Résolu le">{formatDateTime(ticket.resolved_at)}</Detail>}
      </dl>
    </aside>
  )
}

const Detail = ({ label, children }: { label: string; children: React.ReactNode }) => (
  <div><dt>{label}</dt><dd>{children}</dd></div>
)

function Assignee({ ticket, action }: { ticket: TicketDetail; action: Action }) {
  const { organization, user } = useOrganization()
  const { data: members } = useMembers(organization.slug)
  const agents = (members ?? []).filter((member) => member.role !== 'CLIENT').map((member) => member.user)
  // La personne assignée reste affichée pendant le chargement, ou si elle a quitté l'organisation.
  const current = ticket.assigned_to
  const options = !current || agents.some((agent) => agent.id === current.id) ? agents : [current, ...agents]
  const assign = (agent_id: string | null) => action.mutate({ type: 'assign', agent_id })
  return (
    <div className={styles.assign}>
      <SelectField
        label="Assigné à" name="assigned_to" value={current?.id ?? ''} disabled={action.isPending}
        onChange={(event) => assign(event.target.value || null)}
      >
        <option value="">Personne</option>
        {options.map((agent) => (
          <option key={agent.id} value={agent.id}>{fullName(agent)}</option>
        ))}
      </SelectField>
      {current?.id !== user.id && (
        <Button variant="link" disabled={action.isPending} onClick={() => assign(user.id)}>Prendre ce ticket</Button>
      )}
    </div>
  )
}
