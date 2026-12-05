import { useEffect, useRef } from 'react'

import {
  Bot,
  LoaderCircle,
  AlertCircle,
  X,
  User,
} from 'lucide-react'

import WelcomeScreen from '../components/chat/WelcomeScreen'
import ChatComposer from '../components/chat/ChatComposer'
import ChatMessage from '../components/chat/ChatMessage'

import type {
  DisplayTurn,
} from '../hooks/useConversations'


interface CopilotPageProps {
  turns: DisplayTurn[]
  pendingQuery: string | null
  busy: boolean
  error: string | null
  onSend: (message: string) => void
  onClearError: () => void
  onInspect: (turn: DisplayTurn) => void
}


export default function CopilotPage({
  turns,
  pendingQuery,
  busy,
  error,
  onSend,
  onClearError,
  onInspect,
}: CopilotPageProps) {

  const bottomRef = useRef<HTMLDivElement>(null)


  useEffect(() => {

    bottomRef.current?.scrollIntoView({
      behavior: 'smooth',
    })

  }, [turns, pendingQuery])


  return (

    <div className="flex min-h-0 flex-1 flex-col">

      {error && (

        <div
          role="alert"
          className="mx-4 mt-4 flex items-start gap-3 rounded-xl border border-red-500/30 bg-red-500/10 p-4 text-sm text-red-300"
        >

          <AlertCircle
            size={19}
            className="shrink-0"
          />

          <p className="flex-1">

            {error}

          </p>

          <button
            onClick={onClearError}
            aria-label="Dismiss error"
          >

            <X size={18} />

          </button>

        </div>

      )}

      <div className="min-h-0 flex-1 overflow-y-auto">

        {turns.length === 0 && !pendingQuery ? (

          <WelcomeScreen
            disabled={busy}
            onPrompt={onSend}
          />

        ) : (

          <div className="mx-auto max-w-4xl space-y-10 px-4 py-8 md:px-8">

            {turns.map((turn) => (

              <ChatMessage
                key={turn.id}
                turn={turn}
                onInspect={onInspect}
              />

            ))}

            {pendingQuery && (

              <article className="space-y-6">

                <div className="flex justify-end gap-3">

                  <div className="max-w-[85%] whitespace-pre-wrap rounded-2xl border border-blue-500/20 bg-blue-500/10 px-5 py-4 text-sm">

                    {pendingQuery}

                  </div>

                  <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-app-elevated">

                    <User
                      size={17}
                      className="text-app-muted"
                    />

                  </div>

                </div>

                <div className="flex items-start gap-3">

                  <div className="rounded-xl bg-blue-500/10 p-2.5">

                    <Bot
                      size={21}
                      className="text-blue-400"
                    />

                  </div>

                  <div
                    role="status"
                    className="rounded-xl border border-app-border bg-app-surface p-5"
                  >

                    <div className="flex items-center gap-3">

                      <LoaderCircle
                        size={19}
                        className="animate-spin text-blue-400"
                      />

                      <p className="text-sm font-medium">

                        Investigating warehouse operations...

                      </p>

                    </div>

                    <p className="mt-3 text-xs leading-relaxed text-app-muted">

                      Retrieving relevant operational data
                      and preparing an evidence-supported
                      response.

                    </p>

                  </div>

                </div>

              </article>

            )}

            <div ref={bottomRef} />

          </div>

        )}

      </div>

      <ChatComposer
        busy={busy}
        onSend={onSend}
      />

    </div>

  )
}