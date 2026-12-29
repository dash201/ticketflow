import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter, Link, Navigate, Route, Routes } from 'react-router'
import { useOrganizations } from './api/queries'
import { ApiError } from './api/errors'
import { isLoggedIn, subscribe } from './api/session'
import { CardPage, OrganizationLayout, RequireRole, RequireSession } from './components/Layout'
import { buttonClass, ErrorNotice, Loading } from './components/ui'
import { lastOrganization } from './lib/navigation'
import { ForgotPasswordPage, LoginPage, RegisterPage, ResetPasswordPage } from './pages/Account'
import { DashboardPage } from './pages/Dashboard'
import { InvitationPage, NewOrganizationPage } from './pages/Join'
import { MembersPage } from './pages/Members'
import { NewTicketPage } from './pages/NewTicket'
import { GuestTicketPage, PublicFormPage } from './pages/Public'
import { TicketPage } from './pages/Ticket'
import { TicketsPage } from './pages/Tickets'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      // Un refus de l'API (4xx) ne changera pas en insistant.
      retry: (failures, error) => !(error instanceof ApiError && error.status < 500) && failures < 2,
    },
  },
})

// À la déconnexion, on oublie tout : la personne suivante ne doit rien voir de la précédente.
subscribe(() => {
  if (!isLoggedIn()) queryClient.clear()
})

/** Ouvre la dernière organisation consultée, ou propose d'en créer une. */
function HomePage() {
  const { data, error } = useOrganizations()
  if (error) return <CardPage title="Vos organisations"><ErrorNotice error={error} /></CardPage>
  if (!data) return <CardPage title="Vos organisations"><Loading /></CardPage>
  const target = data.find((item) => item.slug === lastOrganization()) ?? data[0]
  return <Navigate to={target ? `/organizations/${target.slug}/tickets` : '/organizations/new'} replace />
}

function NotFoundPage() {
  return (
    <CardPage title="Page introuvable">
      <p>L’adresse est peut-être incomplète.</p>
      <Link to="/" className={buttonClass()}>Aller à l’accueil</Link>
    </CardPage>
  )
}

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route path="login" element={<LoginPage />} />
          <Route path="register" element={<RegisterPage />} />
          <Route path="forgot-password" element={<ForgotPasswordPage />} />
          <Route path="reset-password/:uid/:token" element={<ResetPasswordPage />} />
          <Route path="invitations/:token" element={<InvitationPage />} />
          <Route path="aide/:slug" element={<PublicFormPage />} />
          <Route path="suivi/:token" element={<GuestTicketPage />} />
          <Route element={<RequireSession />}>
            <Route index element={<HomePage />} />
            <Route path="organizations/new" element={<NewOrganizationPage />} />
            <Route path="organizations/:slug" element={<OrganizationLayout />}>
              <Route index element={<Navigate to="tickets" replace />} />
              <Route path="tickets" element={<TicketsPage />} />
              <Route path="tickets/new" element={<NewTicketPage />} />
              <Route path="tickets/:number" element={<TicketPage />} />
              <Route element={<RequireRole role="ADMIN" />}>
                <Route path="dashboard" element={<DashboardPage />} />
                <Route path="members" element={<MembersPage />} />
              </Route>
            </Route>
          </Route>
          <Route path="*" element={<NotFoundPage />} />
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  )
}
