import { Link, Navigate, useParams, useSearchParams } from 'react-router'
import { useForgotPassword, useLogin, useRegister, useResetPassword } from '../api/queries'
import { CardPage, useIsLoggedIn } from '../components/Layout'
import { Button, buttonClass, ErrorNotice, Field, Form, Notice } from '../components/ui'
import { safeNext } from '../lib/navigation'

const PASSWORD_HINT = 'Au moins 8 caractères, pas seulement des chiffres, et différent de votre nom ou email.'

/** Garde la page demandée en passant de la connexion à l'inscription. */
function useNext() {
  const [params] = useSearchParams()
  const next = params.get('next')
  return { next: safeNext(next), suffix: next ? `?next=${encodeURIComponent(next)}` : '' }
}

export function LoginPage() {
  const { next, suffix } = useNext()
  const login = useLogin()
  if (useIsLoggedIn()) return <Navigate to={next} replace />
  return (
    <CardPage title="Se connecter">
      <Form onSubmit={({ email = '', password = '' }) => login.mutate({ email, password })}>
        <ErrorNotice error={login.error} />
        <Field label="Email" name="email" type="email" autoComplete="email" required autoFocus />
        <Field label="Mot de passe" name="password" type="password" autoComplete="current-password" required />
        <Button type="submit" disabled={login.isPending}>Se connecter</Button>
      </Form>
      <p><Link to="/forgot-password">Mot de passe oublié ?</Link></p>
      <p>Pas encore de compte ? <Link to={`/register${suffix}`}>Créer un compte</Link></p>
    </CardPage>
  )
}

export function RegisterPage() {
  const { next, suffix } = useNext()
  const register = useRegister()
  if (useIsLoggedIn()) return <Navigate to={next} replace />
  const { error } = register
  return (
    <CardPage title="Créer un compte">
      <Form
        onSubmit={({ email = '', password = '', first_name = '', last_name = '' }) =>
          register.mutate({ email, password, first_name, last_name })}
      >
        <ErrorNotice error={error} fields={['first_name', 'last_name', 'email', 'password']} />
        <Field label="Prénom" name="first_name" autoComplete="given-name" error={error} required autoFocus />
        <Field label="Nom" name="last_name" autoComplete="family-name" error={error} />
        <Field label="Email" name="email" type="email" autoComplete="email" error={error} required />
        <Field
          label="Mot de passe" name="password" type="password" autoComplete="new-password"
          hint={PASSWORD_HINT} error={error} required
        />
        <Button type="submit" disabled={register.isPending}>Créer un compte</Button>
      </Form>
      <p>Déjà inscrit ? <Link to={`/login${suffix}`}>Se connecter</Link></p>
    </CardPage>
  )
}

export function ForgotPasswordPage() {
  const request = useForgotPassword()
  return (
    <CardPage title="Mot de passe oublié">
      {request.isSuccess ? (
        <Notice success>Si un compte existe avec cette adresse, un email contenant un lien vient de lui être envoyé.</Notice>
      ) : (
        <Form onSubmit={({ email = '' }) => request.mutate(email)}>
          <p>Indiquez votre email : vous recevrez un lien pour choisir un nouveau mot de passe.</p>
          <ErrorNotice error={request.error} fields={['email']} />
          <Field label="Email" name="email" type="email" autoComplete="email" error={request.error} required autoFocus />
          <Button type="submit" disabled={request.isPending}>Recevoir le lien</Button>
        </Form>
      )}
      <p><Link to="/login">Retour à la connexion</Link></p>
    </CardPage>
  )
}

export function ResetPasswordPage() {
  const { uid = '', token = '' } = useParams()
  const reset = useResetPassword()
  if (reset.isSuccess) {
    return (
      <CardPage title="Mot de passe modifié">
        <p>Vous pouvez maintenant vous connecter avec votre nouveau mot de passe.</p>
        <Link to="/login" className={buttonClass()}>Se connecter</Link>
      </CardPage>
    )
  }
  return (
    <CardPage title="Nouveau mot de passe">
      <Form onSubmit={({ new_password = '' }) => reset.mutate({ uid, token, new_password })}>
        <ErrorNotice error={reset.error} fields={['new_password']} />
        <Field
          label="Nouveau mot de passe" name="new_password" type="password" autoComplete="new-password"
          hint={PASSWORD_HINT} error={reset.error} required autoFocus
        />
        <Button type="submit" disabled={reset.isPending}>Changer le mot de passe</Button>
      </Form>
      <p><Link to="/forgot-password">Demander un autre lien</Link></p>
    </CardPage>
  )
}
