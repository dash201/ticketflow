import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { useExportTickets, useTickets } from '../api/queries'
import type { Priority, Status, Ticket } from '../api/types'
import { useOrganization } from '../components/Layout'
import { StatusMark } from '../components/Status'
import { Button, buttonClass, Empty, ErrorNotice, Field, Loading, SelectField } from '../components/ui'
import {
  ORDERINGS, PAGE_SIZE, PRIORITIES, readFilters, updateFilters, type Assigned, type Filters, type Ordering,
} from '../lib/filters'
import {
  formatAge, formatDateTime, fullName, ORDERING_LABELS, PRIORITY_LABELS, requesterName, STATUS_LABELS,
} from '../lib/labels'
import { STATUSES } from '../lib/workflow'
import styles from './Tickets.module.css'

export function TicketsPage() {
  const { organization, user, isStaff } = useOrganization()
  const [params, setParams] = useSearchParams()
  const filters = readFilters(params)
  const { data, error, isPlaceholderData } = useTickets(organization.slug, filters, user.id)
  const exportTickets = useExportTickets(organization.slug, filters, user.id)

  const change = (changes: Partial<Filters>) =>
    setParams((current) => updateFilters(current, changes), { replace: !('page' in changes) })
  const toggleStatus = (status: Status) =>
    change({
      status: filters.status.includes(status)
        ? filters.status.filter((item) => item !== status)
        : [...filters.status, status],
    })
  const isFiltered = Boolean(filters.status.length || filters.priority.length || filters.assigned || filters.search)

  function list() {
    if (error && !data) { // une relecture qui échoue laisse la liste affichée
      return (
        <>
          <ErrorNotice error={error} />
          {filters.page > 1 && <Button variant="quiet" onClick={() => change({ page: 1 })}>Revenir à la première page</Button>}
        </>
      )
    }
    if (!data) return <Loading />
    if (data.count > 0) return <TicketTable tickets={data.tickets} stale={isPlaceholderData} />
    if (isFiltered) {
      return (
        <Empty title="Aucun ticket ne correspond à ces filtres">
          <Button variant="quiet" onClick={() => setParams({})}>Effacer les filtres</Button>
        </Empty>
      )
    }
    return (
      <Empty title="Aucun ticket pour l’instant">
        <p>{isStaff ? 'Les demandes de vos clients arriveront ici.' : 'Décrivez votre problème, l’équipe vous répondra ici.'}</p>
        <Link to="new" className={buttonClass()}>Créer un ticket</Link>
      </Empty>
    )
  }

  return (
    <>
      <title>{`Tickets, ${organization.name} | TicketFlow`}</title>
      <div className={styles.head}>
        <h1>{isStaff ? 'Tickets' : 'Mes tickets'}</h1>
        {isStaff && (
          <Button variant="quiet" disabled={exportTickets.isPending} onClick={() => exportTickets.mutate()}>
            Exporter en CSV
          </Button>
        )}
        <Link to="new" className={buttonClass()}>Créer un ticket</Link>
      </div>
      <ErrorNotice error={exportTickets.error} />

      <search>
        <div className={styles.filters}>
          <SearchField value={filters.search} onChange={(search) => change({ search })} />
          <SelectField
            label="Priorité" name="priority" value={filters.priority[0] ?? ''}
            onChange={(event) => change({ priority: event.target.value ? [event.target.value as Priority] : [] })}
          >
            <option value="">Toutes</option>
            {PRIORITIES.map((priority) => <option key={priority} value={priority}>{PRIORITY_LABELS[priority]}</option>)}
          </SelectField>
          {isStaff && (
            <SelectField
              label="Assigné à" name="assigned" value={filters.assigned}
              onChange={(event) => change({ assigned: event.target.value as Assigned })}
            >
              <option value="">Tout le monde</option>
              <option value="me">Moi</option>
              <option value="none">Personne</option>
            </SelectField>
          )}
          <SelectField
            label="Trier par" name="ordering" value={filters.ordering}
            onChange={(event) => change({ ordering: event.target.value as Ordering })}
          >
            {ORDERINGS.map((ordering) => <option key={ordering} value={ordering}>{ORDERING_LABELS[ordering]}</option>)}
          </SelectField>
        </div>
        <div className={styles.statuses} role="group" aria-label="Statuts">
          {STATUSES.map((status) => (
            <button
              key={status} type="button" data-status={status}
              aria-pressed={filters.status.includes(status)} onClick={() => toggleStatus(status)}
            >
              {STATUS_LABELS[status]}
            </button>
          ))}
        </div>
      </search>

      {list()}
      {data && data.count > 0 && !error && (
        <Pager count={data.count} page={filters.page} onChange={(page) => change({ page })} />
      )}
    </>
  )
}

/** Attend une pause dans la frappe avant de lancer la recherche. */
function SearchField({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  const [text, setText] = useState(value)
  const [applied, setApplied] = useState(value)
  if (value !== applied) {
    // Le filtre a changé ailleurs (bouton « Effacer », page précédente)
    setApplied(value)
    if (value !== text.trim()) setText(value)
  }
  useEffect(() => {
    if (text.trim() === value) return
    const timer = setTimeout(() => onChange(text.trim()), 300)
    return () => clearTimeout(timer)
    // eslint-disable-next-line react-hooks/exhaustive-deps -- `onChange` change à chaque affichage
  }, [text, value])
  return (
    <Field label="Rechercher" name="search" type="search" value={text} onChange={(event) => setText(event.target.value)} />
  )
}

function TicketTable({ tickets, stale }: { tickets: Ticket[]; stale: boolean }) {
  return (
    <table className={`${styles.table} ${stale ? styles.stale : ''}`}>
      <thead>
        <tr><th>Sujet</th><th>Statut</th><th>Priorité</th><th>Assigné à</th><th>Créé</th></tr>
      </thead>
      <tbody>
        {tickets.map((ticket) => (
          <tr key={ticket.id}>
            <td className={styles.subject}>
              <Link to={String(ticket.number)}>{ticket.subject}</Link>
              <span className={styles.reference}>{ticket.reference}, {requesterName(ticket)}</span>
            </td>
            <td><StatusMark status={ticket.status} /></td>
            <td className={ticket.priority === 'URGENT' ? styles.urgent : undefined}>{PRIORITY_LABELS[ticket.priority]}</td>
            <td>{ticket.assigned_to ? fullName(ticket.assigned_to) : <span className={styles.muted}>Personne</span>}</td>
            <td className={styles.nowrap}>
              <time dateTime={ticket.created_at} title={formatDateTime(ticket.created_at)}>{formatAge(ticket.created_at)}</time>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

function Pager({ count, page, onChange }: { count: number; page: number; onChange: (page: number) => void }) {
  const pages = Math.ceil(count / PAGE_SIZE)
  return (
    <nav className={styles.pager} aria-label="Pages">
      <span role="status">{count} {count > 1 ? 'tickets' : 'ticket'}{pages > 1 && `, page ${page} sur ${pages}`}</span>
      {pages > 1 && (
        <div>
          {page > 1 && <Button variant="quiet" onClick={() => onChange(page - 1)}>Page précédente</Button>}
          {page < pages && <Button variant="quiet" onClick={() => onChange(page + 1)}>Page suivante</Button>}
        </div>
      )}
    </nav>
  )
}
