import { useState } from 'react'

import {
  Send,
  LoaderCircle,
  ShieldCheck,
} from 'lucide-react'


interface ChatComposerProps {
  busy: boolean
  onSend: (message: string) => void
}


export default function ChatComposer({
  busy,
  onSend,
}: ChatComposerProps) {

  const [message, setMessage] = useState('')


  function submit() {

    const query = message.trim()

    if (
      busy ||
      !query ||
      query.length > 2000
    ) {
      return
    }

    onSend(query)

    setMessage('')
  }


  return (

    <div className="shrink-0 border-t border-app-border bg-app-background px-4 py-4">

      <form
        onSubmit={(event) => {
          event.preventDefault()
          submit()
        }}
        className="mx-auto max-w-4xl"
      >

        <div className="rounded-2xl border border-app-border bg-app-surface p-3 focus-within:border-blue-500/50">

          <textarea
            value={message}
            onChange={(event) =>
              setMessage(event.target.value)
            }
            onKeyDown={(event) => {

              if (
                event.key === 'Enter' &&
                !event.shiftKey &&
                !event.nativeEvent.isComposing
              ) {

                event.preventDefault()

                submit()
              }

            }}
            maxLength={2000}
            rows={2}
            disabled={busy}
            aria-label="Warehouse investigation message"
            placeholder="Ask about inventory, orders, discrepancies or procedures..."
            className="w-full resize-none bg-transparent px-2 py-1 text-sm leading-relaxed text-app-text outline-none placeholder:text-app-subtle focus-visible:outline-none disabled:opacity-50"
          />

          <div className="flex items-center justify-between px-2 pt-2">

            <span className="text-[11px] text-app-muted">

              {message.length}/2000

            </span>

            <button
              type="submit"
              disabled={busy || !message.trim()}
              aria-label="Send message"
              className="rounded-xl bg-app-primary p-3 text-white transition-colors hover:bg-app-primary-hover disabled:opacity-40"
            >

              {busy ? (

                <LoaderCircle
                  size={19}
                  className="animate-spin"
                />

              ) : (

                <Send size={19} />

              )}

            </button>

          </div>

        </div>

        <div className="mt-3 flex flex-wrap items-center justify-center gap-2 text-[11px] text-app-muted">

          <ShieldCheck size={13} />

          Synthetic historical data.
          Verify findings before operational decisions.

        </div>

      </form>

    </div>
  )
}