import {
  Boxes,
  MessageSquare,
  LayoutDashboard,
  Activity,
  Plus,
  ShieldCheck,
  Trash2,
  History,
  X,
} from 'lucide-react'

import { NavLink } from 'react-router-dom'

import type {
  ConversationSummary,
} from '../../types/api'


interface SidebarProps {
  conversations: ConversationSummary[]
  activeConversationId: string | null
  busy: boolean
  onNewConversation: () => void
  onSelectConversation: (id: string) => void
  onDeleteConversation: (id: string) => void
  onClose: () => void
}


const navigation = [
  {
    label: 'Copilot',
    path: '/',
    icon: MessageSquare,
  },
  {
    label: 'Operations dashboard',
    path: '/dashboard',
    icon: LayoutDashboard,
  },
  {
    label: 'System status',
    path: '/system',
    icon: Activity,
  },
]


export default function Sidebar({
  conversations,
  activeConversationId,
  busy,
  onNewConversation,
  onSelectConversation,
  onDeleteConversation,
  onClose,
}: SidebarProps) {

  return (
    <aside className="flex h-full w-72 shrink-0 flex-col border-r border-app-border bg-app-sidebar">

      <div className="flex items-center gap-3 border-b border-app-border p-5">

        <div className="rounded-xl bg-blue-500/10 p-2.5">
          <Boxes
            size={25}
            className="text-blue-400"
          />
        </div>

        <div className="min-w-0 flex-1">

          <h1 className="text-sm font-semibold">
            Warehouse Copilot
          </h1>

          <p className="text-[11px] text-app-muted">
            Operations Intelligence
          </p>

        </div>

        <button
          onClick={onClose}
          aria-label="Close navigation"
          className="text-app-muted lg:hidden"
        >
          <X size={20} />
        </button>

      </div>

      <div className="p-4">

        <button
          onClick={onNewConversation}
          disabled={busy}
          className="flex w-full items-center justify-center gap-2 rounded-lg bg-app-primary px-3 py-3 text-sm font-medium text-white transition-colors hover:bg-app-primary-hover disabled:opacity-50"
        >

          <Plus size={18} />

          New investigation

        </button>

      </div>

      <nav className="space-y-1 px-3">

        {navigation.map((item) => {

          const Icon = item.icon

          return (
            <NavLink
              key={item.path}
              to={item.path}
              end={item.path === '/'}
              onClick={onClose}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-3 text-sm transition-colors ${
                  isActive
                    ? 'bg-blue-500/10 font-medium text-blue-400'
                    : 'text-app-muted hover:bg-app-elevated hover:text-app-text'
                }`
              }
            >

              <Icon size={18} />

              {item.label}

            </NavLink>
          )
        })}

      </nav>

      <div className="mx-4 my-5 border-t border-app-border" />

      <div className="flex items-center gap-2 px-5 pb-3 text-[11px] font-medium uppercase tracking-wider text-app-muted">

        <History size={14} />

        Recent investigations

      </div>

      <div className="min-h-0 flex-1 overflow-y-auto px-3">

        {conversations.length === 0 && (

          <p className="px-2 py-3 text-xs leading-relaxed text-app-muted">

            No investigations yet. Start a new
            conversation to investigate warehouse operations.

          </p>

        )}

        {conversations.map((conversation) => {

          const id = conversation.conversation_id

          const active =
            id === activeConversationId

          return (

            <div
              key={id}
              className={`group mb-1 flex items-center rounded-lg ${
                active
                  ? 'bg-app-elevated'
                  : 'hover:bg-app-surface'
              }`}
            >

              <button
                onClick={() =>
                  onSelectConversation(id)
                }
                disabled={busy}
                className="flex min-w-0 flex-1 items-center gap-2 px-3 py-3 text-left text-xs disabled:opacity-50"
              >

                <MessageSquare
                  size={15}
                  className="shrink-0 text-app-muted"
                />

                <span className="truncate">
                  {conversation.title}
                </span>

              </button>

              <button
                onClick={() =>
                  onDeleteConversation(id)
                }
                disabled={busy}
                aria-label={`Delete ${conversation.title}`}
                className="mr-2 rounded p-2 text-app-muted hover:bg-red-500/10 hover:text-red-400 disabled:opacity-50"
              >

                <Trash2 size={14} />

              </button>

            </div>
          )
        })}

      </div>

      <div className="space-y-2 border-t border-app-border p-4">

        <div className="flex items-center gap-2 text-xs text-app-muted">

          <ShieldCheck
            size={15}
            className="text-app-success"
          />

          Read-only intelligence

        </div>

        <p className="text-[11px] text-app-muted">

          Synthetic historical data · v1.0.0

        </p>

      </div>

    </aside>
  )
}