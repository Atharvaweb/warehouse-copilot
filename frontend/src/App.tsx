import {
  useState,
  lazy,
  Suspense,
} from 'react'

import {
  BrowserRouter,
  Routes,
  Route,
  Navigate,
  useLocation,
  useNavigate,
} from 'react-router-dom'

import Sidebar from './components/layout/Sidebar'
import Header from './components/layout/Header'

import CopilotPage from './pages/CopilotPage'

import InvestigationInspector from './components/evidence/InvestigationInspector'

import {
  useConversations,
} from './hooks/useConversations'

import type {
  DisplayTurn,
} from './hooks/useConversations'

import {
  useSystemStatus,
} from './hooks/useSystemStatus'

const DashboardPage = lazy(
  () => import('./pages/DashboardPage'),
)

const SystemPage = lazy(
  () => import('./pages/SystemPage'),
)
function Workspace() {

  const navigate = useNavigate()

  const location = useLocation()

  const conversations = useConversations()

  const connectionStatus = useSystemStatus()

  const [menuOpen, setMenuOpen] =
    useState(false)

  const [inspectedTurn, setInspectedTurn] =
    useState<DisplayTurn | null>(null)


  const pageTitle =

    location.pathname === '/dashboard'
      ? 'Operations dashboard'
      : location.pathname === '/system'
        ? 'System status'
        : 'Warehouse Copilot'


  const sidebarProps = {

    conversations: conversations.conversations,

    activeConversationId:
      conversations.activeConversationId,

    busy: conversations.busy,

    onClose: () => setMenuOpen(false),

    onNewConversation: () => {

      setInspectedTurn(null)

      setMenuOpen(false)

      navigate('/')

      void conversations.newConversation()
    },

    onSelectConversation: (id: string) => {

      setInspectedTurn(null)

      setMenuOpen(false)

      navigate('/')

      void conversations.selectConversation(id)
    },

    onDeleteConversation: (id: string) => {

      if (
        window.confirm(
          'Delete this investigation and its conversation history?',
        )
      ) {

        setInspectedTurn(null)

        void conversations.deleteConversation(id)
      }
    },
  }


  return (

    <div className="flex h-dvh overflow-hidden bg-app-background text-app-text">

      <div className="hidden shrink-0 lg:block">

        <Sidebar {...sidebarProps} />

      </div>

      {menuOpen && (

        <div className="fixed inset-0 z-50 lg:hidden">

          <button
            aria-label="Close navigation overlay"
            onClick={() => setMenuOpen(false)}
            className="absolute inset-0 bg-black/60"
          />

          <div className="relative h-full w-fit">

            <Sidebar {...sidebarProps} />

          </div>

        </div>

      )}

      <div className="flex min-w-0 flex-1 flex-col">

        <Header
          title={pageTitle}
          connectionStatus={connectionStatus}
          onOpenMenu={() => setMenuOpen(true)}
        />

        <div className="flex min-h-0 flex-1">

          <Routes>

            <Route
              path="/"
              element={

                <CopilotPage
                  turns={conversations.turns}
                  pendingQuery={conversations.pendingQuery}
                  busy={conversations.busy}
                  error={conversations.error}
                  onSend={(message) => {

                    void conversations.sendMessage(message)
                  }}
                  onClearError={conversations.clearError}
                  onInspect={setInspectedTurn}
                />

              }
            />

            <Route
  path="/dashboard"
  element={
    <Suspense
      fallback={
        <div
          role="status"
          className="flex flex-1 items-center justify-center text-sm text-app-muted"
        >
          Loading operations dashboard...
        </div>
      }
    >
      <DashboardPage />
    </Suspense>
  }
/>

<Route
  path="/system"
  element={
    <Suspense
      fallback={
        <div
          role="status"
          className="flex flex-1 items-center justify-center text-sm text-app-muted"
        >
          Loading system monitoring...
        </div>
      }
    >
      <SystemPage />
    </Suspense>
  }
/>
            <Route
              path="*"
              element={
                <Navigate to="/" replace />
              }
            />

          </Routes>

          {inspectedTurn &&
            location.pathname === '/' && (

              <div className="fixed inset-y-0 right-0 z-40 w-full max-w-[440px] shadow-2xl xl:relative xl:w-[400px]">

                <InvestigationInspector
                  turn={inspectedTurn}
                  onClose={() => setInspectedTurn(null)}
                />

              </div>

            )}

        </div>

      </div>

    </div>
  )
}


export default function App() {

  return (

    <BrowserRouter>

      <Workspace />

    </BrowserRouter>

  )
}