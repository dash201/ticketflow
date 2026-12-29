import { useState } from 'react'
import { useCancelInvitation, useChangeRole, useInvitations, useInvite, useMembers, useRemoveMember } from '../api/queries'
import type { InvitationRole, Role } from '../api/types'
import { useOrganization } from '../components/Layout'
import { Button, ConfirmButton, ErrorNotice, Field, Form, Loading, Notice, SelectField } from '../components/ui'
import { formatDateTime, fullName, ROLE_LABELS } from '../lib/labels'
import styles from './Admin.module.css'

const ROLES: Role[] = ['ADMIN', 'AGENT', 'CLIENT']

export function MembersPage() {
  const { organization } = useOrganization()
  return (
    <div className={styles.page}>
      <title>{`Membres, ${organization.name} | TicketFlow`}</title>
      <h1>Membres</h1>
      <Invite slug={organization.slug} />
      <Invitations slug={organization.slug} />
      <Members slug={organization.slug} />
    </div>
  )
}

function Invite({ slug }: { slug: string }) {
  const invite = useInvite(slug)
  const [sent, setSent] = useState(0) // vide le formulaire après chaque envoi
  return (
    <section className={styles.invite}>
      <h2>Inviter une personne</h2>
      {invite.isSuccess && <Notice success>Invitation envoyée à {invite.variables.email}. Le lien est valable 7 jours.</Notice>}
      <Form
        key={sent}
        onSubmit={({ email = '', role }) =>
          invite.mutate({ email, role: role as InvitationRole }, { onSuccess: () => setSent(sent + 1) })}
      >
        <ErrorNotice error={invite.error} fields={['email', 'role']} />
        <Field label="Email" name="email" type="email" error={invite.error} required />
        <SelectField label="Rôle" name="role" defaultValue="AGENT" error={invite.error}>
          <option value="AGENT">Agent</option>
          <option value="CLIENT">Client</option>
        </SelectField>
        <Button type="submit" disabled={invite.isPending}>Envoyer l’invitation</Button>
      </Form>
    </section>
  )
}

function Invitations({ slug }: { slug: string }) {
  const { data, error } = useInvitations(slug)
  const cancel = useCancelInvitation(slug)
  if (error) return <ErrorNotice error={error} />
  if (!data?.length) return null
  return (
    <section>
      <h2>Invitations en attente</h2>
      <ErrorNotice error={cancel.error} />
      <ul className={styles.list}>
        {data.map((invitation) => (
          <li key={invitation.id}>
            <span className={styles.person}>
              {invitation.email}
              <small>{ROLE_LABELS[invitation.role]}, expire le {formatDateTime(invitation.expires_at)}</small>
            </span>
            <ConfirmButton confirm="Annuler l’invitation" dismiss="Garder" disabled={cancel.isPending} onConfirm={() => cancel.mutate(invitation.id)}>
              Annuler
            </ConfirmButton>
          </li>
        ))}
      </ul>
    </section>
  )
}

function Members({ slug }: { slug: string }) {
  const { user } = useOrganization()
  const { data, error } = useMembers(slug)
  const changeRole = useChangeRole(slug)
  const remove = useRemoveMember(slug)
  if (error) return <ErrorNotice error={error} />
  if (!data) return <Loading />
  return (
    <section>
      <h2>{data.length > 1 ? `${data.length} membres` : 'Vous êtes seul pour l’instant'}</h2>
      <ErrorNotice error={changeRole.error ?? remove.error} />
      <ul className={styles.list}>
        {data.map((member) => {
          const name = fullName(member.user)
          return (
            <li key={member.id}>
              <span className={styles.person}>{name}<small>{member.user.email}</small></span>
              <select
                aria-label={`Rôle de ${name}`} value={member.role} disabled={changeRole.isPending}
                onChange={(event) => changeRole.mutate({ id: member.id, role: event.target.value as Role })}
              >
                {ROLES.map((role) => <option key={role} value={role}>{ROLE_LABELS[role]}</option>)}
              </select>
              {member.user.id !== user.id && (
                <ConfirmButton confirm={`Retirer ${name}`} disabled={remove.isPending} onConfirm={() => remove.mutate(member.id)}>
                  Retirer
                </ConfirmButton>
              )}
            </li>
          )
        })}
      </ul>
    </section>
  )
}
