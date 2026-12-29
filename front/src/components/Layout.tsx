import { useEffect, useSyncExternalStore, type ReactNode } from 'react'
import { Link, Navigate, NavLink, Outlet, useLocation, useNavigate, useOutletContext, useParams } from 'react-router'
import { useLogout, useMe, useOrganizations } from '../api/queries'
import { isLoggedIn, subscribe } from '../api/session'
import type { Organization, Role, User } from '../api/types'
import { fullName } from '../lib/labels'
import { rememberOrganization } from '../lib/navigation'
import { Button, Empty, ErrorNotice, Loading, buttonClass } from './ui'
import styles from './Layout.module.css'

export const useIsLoggedIn = () => useSyncExternalStore(subscribe, isLoggedIn)

/** Réserve les pages qu'il contient aux personnes connectées, et y ramène après la connexion. */
export function RequireSession() {
  const location = useLocation()
  if (useIsLoggedIn()) return <Outlet />
  const next = location.pathname + location.search
  return <Navigate to={next === '/' ? '/login' : `/login?next=${encodeURIComponent(next)}`} replace />
}

/** Page centrée avec un seul sujet : connexion, invitation, création d'une organisation. */
export function CardPage({ title, children }: { title: string; children: ReactNode }) {
  return (
    <main className={styles.auth}>
      <title>{`${title} | TicketFlow`}</title>
      <Link to="/" className={styles.brand}><img src="/favicon.svg" alt="" />TicketFlow</Link>
      <div className={styles.panel}>
        <h1>{title}</h1>
        {children}
      </div>
    </main>
  )
}

/** Page large ouverte sans compte : le suivi d'une demande. */
export function PublicPage({ children }: { children: ReactNode }) {
  return (
    <>
      <header className={styles.bar}>
        <div className={styles.inner}>
          <span className={styles.brand}><img src="/favicon.svg" alt="" />TicketFlow</span>
        </div>
      </header>
      <main className={styles.main}>{children}</main>
    </>
  )
}

interface OrganizationContext {
  organization: Organization
  user: User
  isStaff: boolean
}

export const useOrganization = () => useOutletContext<OrganizationContext>()

/** Charge l'organisation de l'URL et affiche la navigation autour de ses pages. */
export function OrganizationLayout() {
  const { slug = '' } = useParams()
  const navigate = useNavigate()
  const me = useMe()
  const organizations = useOrganizations()
  const logout = useLogout()

  const organization = organizations.data?.find((item) => item.slug === slug)
  const isMember = Boolean(organization)
  useEffect(() => {
    if (isMember) rememberOrganization(slug)
  }, [isMember, slug])

  function content() {
    const error = me.error ?? organizations.error
    if (error) return <ErrorNotice error={error} />
    if (!me.data || !organizations.data) return <Loading />
    if (!organization) {
      return (
        <Empty title="Organisation introuvable">
          <p>Elle n’existe pas, ou vous n’en êtes pas membre.</p>
          <Link to="/" className={buttonClass()}>Voir mes organisations</Link>
        </Empty>
      )
    }
    const context: OrganizationContext = { organization, user: me.data, isStaff: organization.role !== 'CLIENT' }
    return <Outlet key={slug} context={context} />
  }

  const base = `/organizations/${slug}`
  return (
    <>
      <a href="#contenu" className={styles.skip}>Aller au contenu</a>
      <header className={styles.bar}>
        <div className={styles.inner}>
          {organization && (
            <select
              className={styles.org}
              aria-label="Organisation"
              value={slug}
              onChange={(event) => navigate(`/organizations/${event.target.value}/tickets`)}
            >
              {organizations.data?.map((item) => <option key={item.id} value={item.slug}>{item.name}</option>)}
            </select>
          )}
          {organization && (
            <nav className={styles.nav} aria-label="Navigation principale">
              <NavLink to={`${base}/tickets`}>Tickets</NavLink>
              {organization.role === 'ADMIN' && (
                <>
                  <NavLink to={`${base}/dashboard`}>Tableau de bord</NavLink>
                  <NavLink to={`${base}/members`}>Membres</NavLink>
                </>
              )}
            </nav>
          )}
          <div className={styles.user}>
            <Link to="/organizations/new">Nouvelle organisation</Link>
            <span>{me.data && fullName(me.data)}</span>
            <Button variant="link" disabled={logout.isPending} onClick={() => logout.mutate()}>Se déconnecter</Button>
          </div>
        </div>
      </header>
      <main id="contenu" tabIndex={-1} className={styles.main}>{content()}</main>
    </>
  )
}

/** Réserve une page à un rôle. L'API le vérifie aussi : ceci évite seulement une page d'erreur. */
export function RequireRole({ role }: { role: Role }) {
  const context = useOrganization()
  if (context.organization.role === role) return <Outlet context={context} />
  return <Empty title="Page réservée aux admins"><p>Demandez à un admin de l’organisation de vous donner ce rôle.</p></Empty>
}
