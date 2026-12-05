import {
  Bot,
  User,
  Clock,
  CheckCircle2,
  AlertCircle,
  GitBranch,
  FileSearch,
} from 'lucide-react'

import ReactMarkdown from 'react-markdown'

import remarkGfm from 'remark-gfm'

import type {
  DisplayTurn,
} from '../../hooks/useConversations'


interface ChatMessageProps {
  turn: DisplayTurn
  onInspect: (turn: DisplayTurn) => void
}


export default function ChatMessage({
  turn,
  onInspect,
}: ChatMessageProps) {

  const completed =
    turn.status === 'completed'


  return (

    <article className="space-y-6">

      <div className="flex justify-end gap-3">

        <div className="max-w-[85%] whitespace-pre-wrap rounded-2xl rounded-tr-sm border border-blue-500/20 bg-blue-500/10 px-5 py-4 text-sm leading-relaxed">

          {turn.query}

        </div>

        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-app-elevated">

          <User
            size={17}
            className="text-app-muted"
          />

        </div>

      </div>

      <div className="flex items-start gap-3">

        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-blue-500/10">

          <Bot
            size={21}
            className="text-blue-400"
          />

        </div>

        <div className="min-w-0 flex-1">

          <div className="mb-3 flex flex-wrap items-center gap-3">

            <span className="text-sm font-semibold">

              Warehouse Copilot

            </span>

            <span
              className={`flex items-center gap-1 text-[11px] ${
                completed
                  ? 'text-app-success'
                  : 'text-app-warning'
              }`}
            >

              {completed ? (

                <CheckCircle2 size={13} />

              ) : (

                <AlertCircle size={13} />

              )}

              {turn.status.replaceAll('_', ' ')}

            </span>

          </div>

          <div className="rounded-2xl border border-app-border bg-app-surface p-5">

            <div className="agent-markdown">

              <ReactMarkdown
                remarkPlugins={[remarkGfm]}
              >

                {turn.answer}

              </ReactMarkdown>

            </div>

            <div className="mt-5 flex flex-wrap items-center gap-4 border-t border-app-border pt-4 text-xs text-app-muted">

              <span className="flex items-center gap-1.5">

                <Clock size={14} />

                {(turn.executionMs / 1000).toFixed(2)} s

              </span>

              {turn.contextUsed && (

                <span className="flex items-center gap-1.5 text-blue-400">

                  <GitBranch size={14} />

                  Context used

                </span>

              )}

              {turn.response && (

                <>

                  <span>

                    {turn.response.tool_call_count} tool calls

                  </span>

                  <span>

                    {turn.response.evidence.length} evidence sources

                  </span>

                  <button
                    onClick={() => onInspect(turn)}
                    className="ml-auto flex items-center gap-1.5 text-blue-400 hover:text-blue-300"
                  >

                    <FileSearch size={14} />

                    Inspect investigation

                  </button>

                </>

              )}

            </div>

          </div>

        </div>

      </div>

    </article>

  )
}