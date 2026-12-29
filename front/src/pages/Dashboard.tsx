import { Link } from 'react-router'
import { useDashboard } from '../api/queries'
import { useOrganization } from '../components/Layout'
import { ErrorNotice, Loading } from '../components/ui'
import { PRIORITIES } from '../lib/filters'
import { formatHours, fullName, PRIORITY_LABELS, STATUS_LABELS } from '../lib/labels'
import { STATUSES } from '../lib/workflow'
import styles from './Admin.module.css'

const OPEN = 'status=NEW&status=OPEN&status=PENDING'

export function DashboardPage() {
  const { organization } = useOrganization()
  const { data, error } = useDashboard(organization.slug)
  if (error) return <ErrorNotice error={error} />
  if (!data) return <Loading />

  const tickets = `/organizations/${organization.slug}/tickets`
  const open = data.open_tickets
  return (
    <div className={styles.page}>
      <title>{`Tableau de bord, ${organization.name} | TicketFlow`}</title>
      <header>
        <h1 className={styles.summary}>
          {open === 0 ? 'Aucun ticket à traiter' : `${open} ${open > 1 ? 'tickets' : 'ticket'} à traiter`}
        </h1>
        {data.average_resolution_hours !== null && (
          <p>Un ticket est résolu en {formatHours(data.average_resolution_hours)} en moyenne.</p>
        )}
      </header>

      <section>
        <h2>Où en sont les tickets</h2>
        <ol className={styles.counts}>
          {STATUSES.map((status) => (
            <li key={status} data-status={status}>
              <Link to={`${tickets}?status=${status}`}>
                <span className={styles.count}>{data.tickets_by_status[status] ?? 0}</span>
                <span>{STATUS_LABELS[status]}</span>
              </Link>
            </li>
          ))}
        </ol>
      </section>

      <div className={styles.two}>
        <section>
          <h2>Tickets à traiter, par priorité</h2>
          <Bars
            rows={PRIORITIES.map((priority) => ({
              key: priority,
              name: <Link to={`${tickets}?${OPEN}&priority=${priority}`}>{PRIORITY_LABELS[priority]}</Link>,
              value: data.open_tickets_by_priority[priority] ?? 0,
            }))}
          />
        </section>
        <section>
          <h2>Tickets résolus, par agent</h2>
          {data.most_active_agents.length === 0 && <p>Aucun ticket résolu pour l’instant.</p>}
          <Bars
            rows={data.most_active_agents.map(({ user, resolved_tickets }) => ({
              key: user.id,
              name: fullName(user),
              value: resolved_tickets,
            }))}
          />
        </section>
      </div>
    </div>
  )
}

function Bars({ rows }: { rows: { key: string; name: React.ReactNode; value: number }[] }) {
  const max = Math.max(1, ...rows.map((row) => row.value))
  return (
    <ul className={styles.bars}>
      {rows.map(({ key, name, value }) => (
        <li key={key}>
          <span className={styles.name}>{name}</span>
          <span className={styles.track}>
            {value > 0 && <i className={styles.bar} style={{ width: `${(value / max) * 80}%` }} />}
            <span>{value}</span>
          </span>
        </li>
      ))}
    </ul>
  )
}
