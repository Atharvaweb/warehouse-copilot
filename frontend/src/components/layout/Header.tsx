import {
  Menu,
  Database,
  Circle,
} from 'lucide-react'


export type ConnectionStatus =
  | 'checking'
  | 'connected'
  | 'degraded'
  | 'offline'


interface HeaderProps {
  title: string
  connectionStatus: ConnectionStatus
  onOpenMenu: () => void
}


const statusConfig = {

  checking: {
    label: 'Checking system',
    colour: 'text-app-muted',
  },

  connected: {
    label: 'System ready',
    colour: 'text-app-success',
  },

  degraded: {
    label: 'System degraded',
    colour: 'text-app-warning',
  },

  offline: {
    label: 'System unavailable',
    colour: 'text-app-danger',
  },
}


export default function Header({
  title,
  connectionStatus,
  onOpenMenu,
}: HeaderProps) {

  const status =
    statusConfig[connectionStatus]

  return (

    <header className="flex min-h-16 shrink-0 items-center justify-between gap-4 border-b border-app-border bg-app-sidebar/70 px-4 md:px-6">

      <div className="flex items-center gap-3">

        <button
          onClick={onOpenMenu}
          aria-label="Open navigation"
          className="rounded-lg p-2 text-app-muted hover:bg-app-elevated lg:hidden"
        >
          <Menu size={21} />
        </button>

        <h2 className="text-sm font-semibold md:text-base">

          {title}

        </h2>

      </div>

      <div className="flex items-center gap-5">

        <div className="hidden items-center gap-2 text-xs text-app-muted md:flex">

          <Database size={14} />

          Synthetic environment

        </div>

        <div
          className={`flex items-center gap-2 text-xs font-medium ${status.colour}`}
          role="status"
        >

          <Circle
            size={9}
            fill="currentColor"
          />

          {status.label}

        </div>

      </div>

    </header>
  )
}