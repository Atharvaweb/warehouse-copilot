import RiskAssessment from '../risk/RiskAssessment'

import {
  X,
  Activity,
  Database,
  FileSearch,
  Clock,
  GitBranch,
  CheckCircle2,
  AlertCircle,
} from 'lucide-react'

import type {
  DisplayTurn,
} from '../../hooks/useConversations'


interface InspectorProps {
  turn: DisplayTurn
  onClose: () => void
}


export default function InvestigationInspector({
  turn,
  onClose,
}: InspectorProps) {

  const response = turn.response

  if (!response) {
    return null
  }

  return (

    <aside
      aria-label="Investigation details"
      className="flex h-full w-full flex-col border-l border-app-border bg-app-sidebar xl:w-[400px]"
    >

      <div className="flex items-center justify-between border-b border-app-border p-5">

        <div className="flex items-center gap-3">

          <Activity
            size={21}
            className="text-blue-400"
          />

          <h2 className="font-semibold">

            Investigation details

          </h2>

        </div>

        <button
          onClick={onClose}
          aria-label="Close investigation details"
          className="rounded-lg p-2 text-app-muted hover:bg-app-elevated"
        >

          <X size={20} />

        </button>

      </div>

      <div className="min-h-0 flex-1 space-y-6 overflow-y-auto p-5">

        <section>

          <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-app-muted">

            Execution summary

          </h3>

          <div className="grid grid-cols-2 gap-3">

            {[
              {
                label: 'Execution time',
                value: `${response.execution_ms.toFixed(1)} ms`,
              },
              {
                label: 'Tool calls',
                value: response.tool_call_count,
              },
              {
                label: 'Iterations',
                value: response.iteration_count,
              },
              {
                label: 'Evidence sources',
                value: response.evidence.length,
              },
            ].map((metric) => (

              <div
                key={metric.label}
                className="rounded-xl border border-app-border bg-app-surface p-3"
              >

                <p className="text-[11px] text-app-muted">

                  {metric.label}

                </p>

                <p className="mt-2 text-lg font-semibold">

                  {metric.value}

                </p>

              </div>

            ))}

          </div>

          <div className="mt-3 rounded-lg border border-app-border p-3 text-xs">

            <p className="text-app-muted">

              Request ID

            </p>

            <p className="mt-1 break-all font-mono">

              {response.request_id}

            </p>

          </div>

        </section>

        {response.context_used && (

          <section className="rounded-xl border border-blue-500/20 bg-blue-500/10 p-4">

            <h3 className="flex items-center gap-2 text-sm font-medium text-blue-400">

              <GitBranch size={16} />

              Context resolution

            </h3>

            <p className="mt-3 text-xs text-app-muted">

              Original query

            </p>

            <p className="mt-1 text-sm">

              {response.original_query}

            </p>

            <p className="mt-3 text-xs text-app-muted">

              Resolved query

            </p>

            <p className="mt-1 text-sm">

              {response.resolved_query}

            </p>

          </section>

        )}
        {response.evidence
          .filter(
            (item) =>
              item.source_type === 'machine_learning' &&
              item.tool_name === 'order_delay_risk_prediction',
          )
          .map((item) => (

            <RiskAssessment
              key={item.evidence_id}
              evidence={item}
            />

        ))}
        <section>

          <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-app-muted">

            Agent tool activity

          </h3>

          {response.tool_activity.length === 0 && (

            <p className="text-sm text-app-muted">

              No tools were executed.

            </p>

          )}

          <div className="space-y-3">

            {response.tool_activity.map((tool) => (

              <div
                key={tool.call_id}
                className="rounded-xl border border-app-border bg-app-surface p-4"
              >

                <div className="flex items-start gap-2">

                  {tool.status === 'success' ? (

                    <CheckCircle2
                      size={16}
                      className="mt-0.5 shrink-0 text-app-success"
                    />

                  ) : (

                    <AlertCircle
                      size={16}
                      className="mt-0.5 shrink-0 text-app-warning"
                    />

                  )}

                  <div className="min-w-0 flex-1">

                    <p className="break-all text-sm font-medium">

                      {tool.tool_name}

                    </p>

                    <p className="mt-1 text-xs text-app-muted">

                      {tool.status.replaceAll('_', ' ')}

                    </p>

                  </div>

                </div>

                <div className="mt-3 flex items-center gap-2 text-xs text-app-muted">

                  <Clock size={13} />

                  {tool.execution_ms.toFixed(2)} ms

                </div>

                <details className="mt-3">

                  <summary className="cursor-pointer text-xs text-blue-400">

                    Tool arguments

                  </summary>

                  <pre className="mt-2 overflow-x-auto rounded-lg bg-app-background p-3 text-xs text-app-muted">

                    {JSON.stringify(
                      tool.arguments,
                      null,
                      2,
                    )}

                  </pre>

                </details>

                {tool.error && (

                  <p className="mt-2 break-words text-xs text-red-300">

                    {tool.error}

                  </p>

                )}

              </div>

            ))}

          </div>

        </section>

        <section>

          <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-app-muted">

            Supporting evidence

          </h3>

          {response.evidence.length === 0 && (

            <p className="text-sm text-app-muted">

              No supporting evidence returned.

            </p>

          )}

          <div className="space-y-3">

            {response.evidence.map((evidence) => (

              <div
                key={evidence.evidence_id}
                className="rounded-xl border border-app-border bg-app-surface p-4"
              >

                <div className="flex items-center gap-2">

                  {evidence.source_type === 'database' ? (

                    <Database
                      size={16}
                      className="text-blue-400"
                    />

                  ) : (

                    <FileSearch
                      size={16}
                      className="text-blue-400"
                    />

                  )}

                  <span className="text-sm font-medium">

                    [{evidence.evidence_id}]

                  </span>

                </div>

                <p className="mt-2 break-words text-xs">

                  {evidence.reference}

                </p>

                <p className="mt-2 text-xs text-app-muted">

                  {evidence.source_type.replaceAll('_', ' ')}

                </p>

                <details className="mt-3">

                  <summary className="cursor-pointer text-xs text-blue-400">

                    Inspect source data

                  </summary>

                  <pre className="mt-2 max-h-80 overflow-auto rounded-lg bg-app-background p-3 text-xs text-app-muted">

                    {JSON.stringify(
                      evidence.content,
                      null,
                      2,
                    )}

                  </pre>

                </details>

              </div>

            ))}

          </div>

        </section>

        {response.citations.length > 0 && (

          <section>

            <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-app-muted">

              Citations

            </h3>

            {response.citations.map((citation, index) => (

              <p
                key={index}
                className="mb-2 break-words rounded-lg bg-app-surface p-3 text-xs"
              >

                {citation}

              </p>

            ))}

          </section>

        )}

        {(response.warnings.length > 0 ||
          response.errors.length > 0) && (

          <section>

            <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-app-warning">

              Investigation limitations

            </h3>

            {[...response.warnings, ...response.errors]
              .map((message, index) => (

                <p
                  key={index}
                  className="mb-2 break-words rounded-lg bg-amber-500/10 p-3 text-xs text-amber-300"
                >

                  {message}

                </p>

              ))}

          </section>

        )}

      </div>

      <div className="border-t border-app-border p-4 text-[11px] leading-relaxed text-app-muted">

        Tool activity represents recorded execution events,
        not the model's private reasoning. Evidence describes
        synthetic historical data.

      </div>

    </aside>
  )
}