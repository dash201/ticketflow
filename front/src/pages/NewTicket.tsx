import { Link, useNavigate } from 'react-router'
import { useCreateTicket } from '../api/queries'
import type { Priority } from '../api/types'
import { useOrganization } from '../components/Layout'
import { Button, ErrorNotice, Field, Form, SelectField, TextAreaField } from '../components/ui'
import { PRIORITIES } from '../lib/filters'
import { PRIORITY_LABELS } from '../lib/labels'
import styles from './Ticket.module.css'

export function NewTicketPage() {
  const { organization } = useOrganization()
  const navigate = useNavigate()
  const create = useCreateTicket(organization.slug)
  const base = `/organizations/${organization.slug}/tickets`
  return (
    <div className={styles.newTicket}>
      <title>{`Créer un ticket, ${organization.name} | TicketFlow`}</title>
      <p><Link to={base}>Retour aux tickets</Link></p>
      <h1>Créer un ticket</h1>
      <Form
        onSubmit={({ subject = '', description = '', priority }) =>
          create.mutate({ subject, description, priority: priority as Priority }, {
            onSuccess: (ticket) => navigate(`${base}/${ticket.number}`),
          })}
      >
        <ErrorNotice error={create.error} fields={['subject', 'description', 'priority']} />
        <Field label="Sujet" name="subject" maxLength={255} error={create.error} required autoFocus />
        <TextAreaField
          label="Description" name="description" rows={7} error={create.error} required
          hint="Ce que vous faisiez, ce qui s’est passé, et le message d’erreur s’il y en a un."
        />
        <SelectField label="Priorité" name="priority" defaultValue="MEDIUM" error={create.error}>
          {PRIORITIES.map((priority) => <option key={priority} value={priority}>{PRIORITY_LABELS[priority]}</option>)}
        </SelectField>
        <div><Button type="submit" disabled={create.isPending}>Créer le ticket</Button></div>
      </Form>
    </div>
  )
}
