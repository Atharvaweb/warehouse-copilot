import { useEffect, useState } from 'react'

import {
  Activity,
  CheckCircle2,
  AlertCircle,
  RefreshCw,
  LoaderCircle,
  ShieldCheck,
  Database,
  BrainCircuit,
  Wrench,
  Server,
  Clock,
} from 'lucide-react'

import { warehouseAPI, APIError } from '../api/client'

import type {
  ReadinessResponse,
  SystemInfoResponse,
  ToolsResponse,
} from '../types/api'


interface SystemData {
  readiness: ReadinessResponse
  info: SystemInfoResponse
  tools: ToolsResponse
  checkedAt: string
}


function formatLabel(value: string) {
  return value
    .replaceAll('_', ' ')
    .replace(/\b\w/g, (char) => char.toUpperCase())
}


export default function SystemPage() {

  const [data, setData] =
    useState<SystemData | null>(null)

  const [loading, setLoading] =
    useState(true)

  const [error, setError] =
    useState<string | null>(null)

  const [refreshKey, setRefreshKey] =
    useState(0)


  useEffect(() => {

    const controller = new AbortController()

    Promise.all([
      warehouseAPI.getReadiness(controller.signal),
      warehouseAPI.getSystemInfo(controller.signal),
      warehouseAPI.getTools(controller.signal),
    ])
      .then(([readiness, info, tools]) => {

        if (controller.signal.aborted) {
          return
        }

        setData({
          readiness,
          info,
          tools,
          checkedAt: new Date().toISOString(),
        })

      })
      .catch((err: unknown) => {

        if (!controller.signal.aborted) {

          setError(
            err instanceof APIError
              ? err.message
              : 'Unable to retrieve system information.',
          )
        }

      })
      .finally(() => {

        if (!controller.signal.aborted) {
          setLoading(false)
        }

      })

    return () => controller.abort()

  }, [refreshKey])


  function refresh() {

    setLoading(true)
    setError(null)
    setRefreshKey((previous) => previous + 1)
  }


  const availableDependencies =
    data?.readiness.dependencies.filter(
      (dependency) =>
        dependency.status === 'available',
    ).length ?? 0


  return (

    <main className="min-w-0 flex-1 overflow-y-auto">

      <div className="mx-auto max-w-7xl space-y-6 p-5 md:p-8">

        <header className="flex flex-wrap items-start justify-between gap-4">

          <div>

            <p className="mb-2 text-xs font-medium uppercase tracking-wider text-blue-400">
              Platform monitoring
            </p>

            <h1 className="text-3xl font-semibold">
              System status
            </h1>

            <p className="mt-2 text-sm text-app-muted">
              Monitor intelligence services,
              dependencies and operational configuration.
            </p>

          </div>

          <button
            onClick={refresh}
            disabled={loading}
            className="flex items-center gap-2 rounded-lg border border-app-border bg-app-surface px-4 py-2.5 text-sm hover:bg-app-elevated disabled:opacity-50"
          >

            <RefreshCw
              size={16}
              className={loading ? 'animate-spin' : ''}
            />

            Refresh status

          </button>

        </header>


        {loading && (

          <div role="status" className="flex items-center gap-3 rounded-xl border border-app-border bg-app-surface p-5 text-sm text-app-muted">

            <LoaderCircle
              size={22}
              className="animate-spin text-blue-400"
            />

            Checking system dependencies...

          </div>

        )}


        {error && (

          <div role="alert" className="rounded-xl border border-red-500/30 bg-red-500/10 p-5">

            <div className="flex items-center gap-2 text-red-400">

              <AlertCircle size={20} />

              System information unavailable

            </div>

            <p className="mt-2 text-sm text-app-muted">
              {error}
            </p>

            <button
              onClick={refresh}
              disabled={loading}
              className="mt-4 rounded-lg bg-app-primary px-4 py-2 text-sm text-white"
            >
              Try again
            </button>

          </div>

        )}


        {data && !error && !loading && (

          <>

            <section className="rounded-xl border border-app-border bg-app-surface p-6">

              <div className="flex flex-wrap items-center justify-between gap-4">

                <div className="flex items-center gap-4">

                  {data.readiness.status === 'ready' ? (

                    <CheckCircle2
                      size={36}
                      className="text-app-success"
                    />

                  ) : (

                    <AlertCircle
                      size={36}
                      className={
                        data.readiness.status === 'not_ready'
                          ? 'text-app-danger'
                          : 'text-app-warning'
                      }
                    />

                  )}

                  <div>

                    <h2 className="text-xl font-semibold">

                      {data.readiness.status === 'ready'
                        ? 'All dependency checks passed'
                        : data.readiness.status === 'degraded'
                          ? 'System operating with limitations'
                          : 'Required dependencies unavailable'}

                    </h2>

                    <p className="mt-1 text-sm text-app-muted">

                      {availableDependencies} of{' '}
                      {data.readiness.dependencies.length}{' '}
                      dependencies available

                    </p>

                  </div>

                </div>

                <span className="rounded-lg bg-app-background px-4 py-2 text-sm font-medium">

                  {formatLabel(data.readiness.status)}

                </span>

              </div>

            </section>


            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">

              {[
                {
                  label: 'Available dependencies',
                  value: `${availableDependencies}/${data.readiness.dependencies.length}`,
                  icon: Server,
                },
                {
                  label: 'Registered tools',
                  value: data.tools.total,
                  icon: Wrench,
                },
                {
                  label: 'Readiness execution',
                  value: `${data.readiness.execution_ms.toFixed(1)} ms`,
                  icon: Activity,
                },
                {
                  label: 'Active conversations',
                  value: data.info.conversations.active_conversations,
                  icon: BrainCircuit,
                },
              ].map((metric) => {

                const Icon = metric.icon

                return (

                  <article
                    key={metric.label}
                    className="rounded-xl border border-app-border bg-app-surface p-5"
                  >

                    <Icon
                      size={21}
                      className="mb-4 text-blue-400"
                    />

                    <p className="text-xs text-app-muted">
                      {metric.label}
                    </p>

                    <p className="mt-2 text-2xl font-semibold">
                      {metric.value}
                    </p>

                  </article>

                )
              })}

            </div>


            <section className="rounded-xl border border-app-border bg-app-surface p-5">

              <h2 className="mb-5 flex items-center gap-2 font-semibold">

                <Server
                  size={19}
                  className="text-blue-400"
                />

                Dependency health

              </h2>

              <div className="space-y-3">

                {data.readiness.dependencies.map(
                  (dependency) => (

                    <article
                      key={dependency.name}
                      className="rounded-xl border border-app-border bg-app-background p-4"
                    >

                      <div className="flex flex-wrap items-center justify-between gap-3">

                        <div className="flex items-center gap-3">

                          {dependency.status === 'available' ? (

                            <CheckCircle2
                              size={18}
                              className="text-app-success"
                            />

                          ) : (

                            <AlertCircle
                              size={18}
                              className="text-app-warning"
                            />

                          )}

                          <div>

                            <p className="text-sm font-medium">

                              {formatLabel(dependency.name)}

                            </p>

                            <p className="mt-1 text-xs text-app-muted">

                              {dependency.required
                                ? 'Required dependency'
                                : 'Optional dependency'}

                            </p>

                          </div>

                        </div>

                        <span className="text-xs text-app-muted">

                          {dependency.execution_ms.toFixed(2)} ms

                        </span>

                      </div>

                      <p className="mt-3 text-xs leading-relaxed text-app-muted">

                        {dependency.message}

                      </p>

                    </article>

                  ),
                )}

              </div>

            </section>


            <div className="grid gap-5 xl:grid-cols-2">

              <section className="rounded-xl border border-app-border bg-app-surface p-5">

                <h2 className="mb-5 flex items-center gap-2 font-semibold">

                  <BrainCircuit
                    size={19}
                    className="text-blue-400"
                  />

                  Agent configuration

                </h2>

                <div className="space-y-3">

                  {[
                    ['Language model', data.info.agent.llm_model],
                    ['Routing strategy', data.info.agent.routing_strategy],
                    ['Response strategy', data.info.agent.response_strategy],
                    ['Maximum iterations', data.info.agent.max_iterations],
                    ['Maximum tool calls', data.info.agent.max_tool_calls],
                    ['Calls per iteration', data.info.agent.max_tool_calls_per_iteration],
                    ['Maximum query length', `${data.info.agent.max_query_length} characters`],
                  ].map(([label, value]) => (

                    <div
                      key={label}
                      className="flex flex-wrap justify-between gap-2 border-b border-app-border pb-3 text-sm"
                    >

                      <span className="text-app-muted">
                        {label}
                      </span>

                      <span className="font-medium">
                        {value}
                      </span>

                    </div>

                  ))}

                </div>

              </section>


              <section className="rounded-xl border border-app-border bg-app-surface p-5">

                <h2 className="mb-5 flex items-center gap-2 font-semibold">

                  <Database
                    size={19}
                    className="text-blue-400"
                  />

                  Conversation configuration

                </h2>

                <div className="space-y-3">

                  {[
                    ['Storage', formatLabel(data.info.conversations.storage)],
                    ['Active conversations', data.info.conversations.active_conversations],
                    ['Maximum conversations', data.info.conversations.max_conversations],
                    ['History messages', data.info.conversations.max_history_messages],
                    ['Session expiration', `${data.info.conversations.ttl_minutes} minutes`],
                    ['Concurrent investigations', data.info.conversations.max_concurrent_investigations],
                  ].map(([label, value]) => (

                    <div
                      key={label}
                      className="flex flex-wrap justify-between gap-2 border-b border-app-border pb-3 text-sm"
                    >

                      <span className="text-app-muted">
                        {label}
                      </span>

                      <span className="font-medium">
                        {value}
                      </span>

                    </div>

                  ))}

                </div>

                <p className="mt-4 text-xs leading-relaxed text-app-warning">

                  Conversations are stored in memory
                  and are lost when the backend restarts.

                </p>

              </section>

            </div>


            <section className="rounded-xl border border-app-border bg-app-surface p-5">

              <h2 className="mb-5 flex items-center gap-2 font-semibold">

                <Wrench
                  size={19}
                  className="text-blue-400"
                />

                Registered intelligence tools

              </h2>

              <div className="grid gap-3 md:grid-cols-2">

                {data.tools.tools.map((tool) => (

                  <article
                    key={tool.name}
                    className="rounded-xl border border-app-border bg-app-background p-4"
                  >

                    <p className="break-all text-sm font-medium">

                      {formatLabel(tool.name)}

                    </p>

                    <p className="mt-2 text-xs leading-relaxed text-app-muted">

                      {tool.description}

                    </p>

                    <div className="mt-3 flex items-center gap-2 text-xs text-app-success">

                      <ShieldCheck size={14} />

                      {tool.read_only
                        ? 'Read-only tool'
                        : 'Write-enabled tool'}

                    </div>

                    <details className="mt-4">

                      <summary className="cursor-pointer text-xs text-blue-400">

                        Input schema

                      </summary>

                      <pre className="mt-3 max-h-64 overflow-auto rounded-lg bg-app-surface p-3 text-xs text-app-muted">

                        {JSON.stringify(
                          tool.input_schema,
                          null,
                          2,
                        )}

                      </pre>

                    </details>

                  </article>

                ))}

              </div>

            </section>


            <section className="rounded-xl border border-app-border bg-app-surface p-5">

              <h2 className="mb-5 font-semibold">

                Implemented capabilities

              </h2>

              <div className="grid gap-3 sm:grid-cols-2">

                {Object.entries(
                  data.info.capabilities,
                ).map(([name, enabled]) => (

                  <div
                    key={name}
                    className="flex items-center justify-between gap-3 rounded-lg border border-app-border p-3 text-sm"
                  >

                    <span className="text-app-muted">

                      {formatLabel(name)}

                    </span>

                    <span className={
                      enabled
                        ? 'text-app-success'
                        : 'text-app-subtle'
                    }>

                      {enabled
                        ? 'Implemented'
                        : 'Not implemented'}

                    </span>

                  </div>

                ))}

              </div>

            </section>


            <section className="rounded-xl border border-amber-500/20 bg-amber-500/5 p-5">

              <h2 className="flex items-center gap-2 font-semibold text-app-warning">

                <AlertCircle size={18} />

                Readiness limitations

              </h2>

              <ul className="mt-4 list-disc space-y-2 pl-5 text-sm text-app-muted">

                {data.readiness.limitations.map(
                  (limitation, index) => (

                    <li key={index}>
                      {limitation}
                    </li>

                  ),
                )}

                <li>
                  This is an unauthenticated local
                  demonstration environment.
                </li>

                <li>
                  All warehouse data is synthetic
                  and historical.
                </li>

              </ul>

            </section>


            <footer className="flex flex-wrap justify-between gap-3 pb-4 text-xs text-app-muted">

              <span className="flex items-center gap-2">

                <Clock size={14} />

                Last checked:{' '}

                {new Date(
                  data.checkedAt,
                ).toLocaleString('en-GB')}

              </span>

              <span>

                API version {data.info.application.version}

              </span>

            </footer>

          </>

        )}

      </div>

    </main>
  )
}