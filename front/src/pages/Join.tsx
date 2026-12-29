import { Link, useNavigate, useParams } from 'react-router'
import { useAcceptInvitation, useCreateOrganization, useLogout, useMe, useOrganizations } from '../api/queries'
import { CardPage, useIsLoggedIn } from '../components/Layout'
import { Button, buttonClass, ErrorNotice, Field, Form } from '../components/ui'

export function InvitationPage() {
  const { token = '' } = useParams()
  if (useIsLoggedIn()) return <AcceptInvitation token={token} />
  const next = `?next=${encodeURIComponent(`/invitations/${token}`)}`
  return (
    <CardPage title="Vous êtes invité">
      <p>Pour rejoindre l’organisation, utilisez un compte avec l’adresse email qui a reçu l’invitation.</p>
      <Link to={`/register${next}`} className={buttonClass()}>Créer un compte</Link>
      <Link to={`/login${next}`} className={buttonClass('quiet')}>J’ai déjà un compte</Link>
    </CardPage>
  )
}

function AcceptInvitation({ token }: { token: string }) {
  const navigate = useNavigate()
  const me = useMe()
  const accept = useAcceptInvitation()
  const logout = useLogout()
  return (
    <CardPage title="Rejoindre l’organisation">
      <ErrorNotice error={accept.error} />
      <p>Vous êtes connecté avec {me.data?.email ?? '…'}.</p>
      <Button
        disabled={accept.isPending}
        onClick={() => accept.mutate(token, {
          onSuccess: ({ slug }) => navigate(`/organizations/${slug}/tickets`, { replace: true }),
        })}
      >
        Accepter l’invitation
      </Button>
      {/* La page reste ouverte : elle propose alors de se connecter avec la bonne adresse. */}
      <Button variant="quiet" disabled={logout.isPending} onClick={() => logout.mutate()}>Utiliser un autre compte</Button>
    </CardPage>
  )
}

export function NewOrganizationPage() {
  const navigate = useNavigate()
  const create = useCreateOrganization()
  const organizations = useOrganizations()
  const logout = useLogout()
  return (
    <CardPage title="Créer une organisation">
      <p>Vous en serez l’admin. Si votre équipe utilise déjà TicketFlow, demandez-lui plutôt une invitation.</p>
      <Form
        onSubmit={({ name = '' }) => create.mutate(name, {
          onSuccess: ({ slug }) => navigate(`/organizations/${slug}/tickets`),
        })}
      >
        <ErrorNotice error={create.error} fields={['name']} />
        <Field label="Nom de l’organisation" name="name" maxLength={100} error={create.error} required autoFocus />
        <Button type="submit" disabled={create.isPending}>Créer l’organisation</Button>
      </Form>
      {organizations.data?.length ? (
        <p><Link to="/">Revenir à mes tickets</Link></p>
      ) : (
        <p><Button variant="link" disabled={logout.isPending} onClick={() => logout.mutate()}>Se déconnecter</Button></p>
      )}
    </CardPage>
  )
}
