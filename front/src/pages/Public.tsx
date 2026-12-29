import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { ApiError } from '../api/errors'
import {
  useClaimTicket, useGuestAction, useGuestTicket, useLogout, useMe, usePublicOrganization, useSendRequest,
} from '../api/queries'
import type { GuestTicket } from '../api/types'
import { Composer, ComposerActions, Conversation, Event, Message } from '../components/Conversation'
import { CardPage, PublicPage, useIsLoggedIn } from '../components/Layout'
import { StatusLine } from '../components/Status'
import { Button, buttonClass, Empty, ErrorNotice, Field, Form, Loading, TextAreaField } from '../components/ui'
import { describeStatus } from '../lib/timeline'
import { allowedTargets, visitedStatuses } from '../lib/workflow'
import styles from './Ticket.module.css'

const MAX_LENGTH = 10_000 // comme l'API

/** Formulaire ouvert à tous : un client envoie une demande sans compte. */
export function PublicFormPage() {
  const { slug = '' } = useParams()
  const { data: organization, error } = usePublicOrganization(slug)
  const send = useSendRequest(slug)

  if (error instanceof ApiError && error.status === 404) {
    return (
      <CardPage title="Formulaire indisponible">
        <p>Vérifiez l’adresse, ou demandez à l’organisation comment la contacter.</p>
      </CardPage>
    )
  }
  if (!organization) {
    return <CardPage title="Envoyer une demande">{error ? <ErrorNotice error={error} /> : <Loading />}</CardPage>
  }
  if (send.isSuccess) {
    return (
      <CardPage title="Demande envoyée">
        <p>
          {organization.name} a reçu votre demande {send.data.reference}. Un email vient de partir
          vers {send.variables.email} : son lien permet de suivre la demande et d’y répondre.
        </p>
        <p>Rien reçu ? Regardez dans les indésirables, ou vérifiez l’adresse ci-dessus.</p>
        <Button variant="quiet" onClick={() => send.reset()}>Envoyer une autre demande</Button>
      </CardPage>
    )
  }
  return (
    <CardPage title={`Contacter ${organization.name}`}>
      {organization.logo_url && (
        <img className={styles.logo} src={organization.logo_url} alt="" referrerPolicy="no-referrer" />
      )}
      <Form
        onSubmit={({ name = '', email = '', subject = '', description = '' }) =>
          send.mutate({ name, email, subject, description })}
      >
        <ErrorNotice error={send.error} fields={['name', 'email', 'subject', 'description']} />
        <Field label="Votre nom" name="name" autoComplete="name" maxLength={150} error={send.error} required />
        <Field
          label="Email" name="email" type="email" autoComplete="email" error={send.error} required
          hint="Vous y recevrez un lien pour suivre votre demande, sans créer de compte."
        />
        <Field label="Sujet" name="subject" maxLength={255} error={send.error} required />
        <TextAreaField
          label="Votre demande" name="description" rows={6} maxLength={MAX_LENGTH} error={send.error} required
        />
        <Button type="submit" disabled={send.isPending}>Envoyer la demande</Button>
      </Form>
    </CardPage>
  )
}

/** Suivi d'une demande par le lien reçu par email. */
export function GuestTicketPage() {
  const { token = '' } = useParams()
  const { data: ticket, error } = useGuestTicket(token)
  const action = useGuestAction(token)

  if (error instanceof ApiError && error.status === 404) {
    return (
      <CardPage title="Lien invalide">
        <p>Vérifiez que l’adresse est complète. Si vous avez ajouté cette demande à votre compte, connectez-vous.</p>
        <Link to="/" className={buttonClass()}>Voir mes tickets</Link>
      </CardPage>
    )
  }
  if (!ticket) return <PublicPage>{error ? <ErrorNotice error={error} /> : <Loading />}</PublicPage>

  // Le nouveau statut s'affiche dès le clic. Si l'API le refuse, l'ancien revient avec l'erreur.
  const status = action.isPending && action.variables.type === 'status' ? action.variables.status : ticket.status

  return (
    <PublicPage>
      <article>
        <title>{`${ticket.reference} ${ticket.subject} | TicketFlow`}</title>
        <header className={styles.head}>
          <p className={styles.reference}>{ticket.organization}, demande {ticket.reference}</p>
          <h1>{ticket.subject}</h1>
        </header>
        <StatusLine
          status={status}
          visited={visitedStatuses(status, ticket.timeline)}
          targets={allowedTargets(status, { role: 'CLIENT', isAuthor: true })}
          disabled={action.isPending}
          onChange={(status) => action.mutate({ type: 'status', status })}
        />
        <div className={styles.columns}>
          <div>
            {action.variables?.type === 'status' && <ErrorNotice error={action.error} />}
            <GuestConversation ticket={ticket} />
            <Reply action={action} />
          </div>
          <aside className={styles.side} aria-label="Votre compte"><Claim token={token} /></aside>
        </div>
      </article>
    </PublicPage>
  )
}

function GuestConversation({ ticket }: { ticket: GuestTicket }) {
  return (
    <Conversation>
      <Message name={ticket.guest_name} date={ticket.created_at} body={ticket.description} />
      {ticket.timeline.map((entry) => {
        if (entry.type === 'comment') {
          return <Message key={entry.id} name={entry.author ?? ''} date={entry.created_at} body={entry.body} />
        }
        // La création du ticket est déjà racontée par la demande, affichée en premier.
        return entry.old_value && (
          <Event key={entry.id} date={entry.created_at}>{describeStatus(entry.author, entry.new_value)}</Event>
        )
      })}
    </Conversation>
  )
}

function Reply({ action }: { action: ReturnType<typeof useGuestAction> }) {
  const [body, setBody] = useState('')
  return (
    <Composer
      label="Votre réponse" value={body} maxLength={MAX_LENGTH} onChange={setBody}
      onSubmit={() => action.mutate({ type: 'comment', body }, { onSuccess: () => setBody((current) => (current === body ? '' : current)) })}
    >
      {action.variables?.type === 'comment' && <ErrorNotice error={action.error} />}
      <ComposerActions><Button type="submit" disabled={action.isPending}>Répondre</Button></ComposerActions>
    </Composer>
  )
}

/** Propose un compte à qui le souhaite. Rien n'y oblige. */
function Claim({ token }: { token: string }) {
  if (useIsLoggedIn()) return <ClaimButton token={token} />
  const next = `?next=${encodeURIComponent(`/suivi/${token}`)}`
  return (
    <Empty title="Suivre toutes vos demandes">
      <p>Avec un compte, facultatif, vous les retrouvez au même endroit. Utilisez l’adresse qui a reçu ce lien.</p>
      <Link to={`/register${next}`} className={buttonClass('quiet')}>Créer un compte</Link>
      <Link to={`/login${next}`}>J’ai déjà un compte</Link>
    </Empty>
  )
}

function ClaimButton({ token }: { token: string }) {
  const navigate = useNavigate()
  const me = useMe()
  const claim = useClaimTicket(token)
  const logout = useLogout()
  return (
    <Empty title="Ajouter à votre compte">
      <p>
        Vous êtes connecté avec {me.data?.email ?? '…'}. Toutes les demandes envoyées avec cette adresse
        rejoindront votre compte, et ce lien ne servira plus.
      </p>
      <ErrorNotice error={claim.error} />
      <Button
        disabled={claim.isPending}
        onClick={() => claim.mutate(undefined, {
          onSuccess: ({ organization, number }) =>
            navigate(`/organizations/${organization}/tickets/${number}`, { replace: true }),
        })}
      >
        Ajouter mes demandes
      </Button>
      <Button variant="link" disabled={logout.isPending} onClick={() => logout.mutate()}>Se déconnecter</Button>
    </Empty>
  )
}
