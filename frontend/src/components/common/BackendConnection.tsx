import { useState } from 'react'

import {
  Activity,
  CheckCircle2,
  AlertCircle,
  RefreshCw,
  LoaderCircle,
} from 'lucide-react'

import {
  warehouseAPI,
  APIError,
} from '../../api/client'

import type {
  ReadinessResponse,
  DashboardResponse,
  ToolsResponse,
} from '../../types/api'


export default function BackendConnection() {

  const [loading, setLoading] = useState(false)

  const [error, setError] = useState<string | null>(null)

  const [readiness, setReadiness] =
    useState<ReadinessResponse | null>(null)

  const [dashboard, setDashboard] =
    useState<DashboardResponse | null>(null)

  const [tools, setTools] =
    useState<ToolsResponse | null>(null)


  async function verifyConnection() {

    setLoading(true)
    setError(null)
    setReadiness(null)
    setDashboard(null)
    setTools(null)

    try {

      await warehouseAPI.getHealth()

      const ready = await warehouseAPI.getReadiness()

      setReadiness(ready)

      if (ready.status === 'not_ready') {

        setError(
          'The backend is running, but a required dependency is unavailable.',
        )

        return
      }

      const toolResult = await warehouseAPI.getTools()

      setTools(toolResult)

      const dashboardResult =
        await warehouseAPI.getDashboard()

      setDashboard(dashboardResult)

    } catch (err) {

      setError(
        err instanceof APIError
          ? err.message
          : 'Unexpected connection error.',
      )

    } finally {

      setLoading(false)
    }
  }


  return (
    <section className="mt-8 rounded-2xl border border-app-border bg-app-surface p-6">

      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">

        <div className="flex items-center gap-3">

          <Activity
            size={24}
            className="text-blue-400"
          />

          <div>
            <h2 className="font-semibold">
              Backend connectivity
            </h2>

            <p className="text-sm text-app-muted">
              Live warehouse intelligence API verification
            </p>
          </div>

        </div>

        <button
          onClick={verifyConnection}
          disabled={loading}
          className="flex items-center gap-2 rounded-lg bg-app-primary px-4 py-2 text-sm font-medium text-white hover:bg-app-primary-hover disabled:opacity-50"
        >

          {loading ? (
            <LoaderCircle
              size={16}
              className="animate-spin"
            />
          ) : (
            <RefreshCw size={16} />
          )}

          {loading ? 'Checking...' : 'Test connection'}

        </button>

      </div>

      {error && (

        <div
          role="alert"
          className="mb-4 flex items-center gap-3 rounded-lg border border-red-500/30 bg-red-500/10 p-4 text-sm text-red-300"
        >

          <AlertCircle
            size={20}
            className="shrink-0"
          />

          {error}

        </div>
      )}

      {readiness && (

        <div className="space-y-3">

          <p className="text-sm font-medium">

            System status:

            <span className={
              readiness.status === 'ready'
                ? 'ml-2 text-app-success'
                : 'ml-2 text-app-warning'
            }>

              {readiness.status.toUpperCase()}

            </span>

          </p>

          {readiness.dependencies.map((dependency) => (

            <div
              key={dependency.name}
              className="flex items-center justify-between rounded-lg border border-app-border p-3 text-sm"
            >

              <span className="flex items-center gap-2">

                {dependency.status === 'available' ? (

                  <CheckCircle2
                    size={16}
                    className="text-app-success"
                  />

                ) : (

                  <AlertCircle
                    size={16}
                    className="text-app-warning"
                  />

                )}

                {dependency.name.replaceAll('_', ' ')}

              </span>

              <span className="text-app-muted">

                {dependency.status}

              </span>

            </div>

          ))}

        </div>

      )}

      {dashboard?.status === 'success' && (

        <div className="mt-6 grid grid-cols-2 gap-3 md:grid-cols-4">

          {[
            {
              label: 'Warehouses',
              value: dashboard.overview.warehouses,
            },
            {
              label: 'Material SKUs',
              value: dashboard.overview.material_skus,
            },
            {
              label: 'Customer orders',
              value: dashboard.overview.customer_orders,
            },
            {
              label: 'Agent tools',
              value: tools?.total ?? 0,
            },
          ].map((metric) => (

            <div
              key={metric.label}
              className="rounded-xl bg-app-elevated p-4"
            >

              <p className="text-xs text-app-muted">
                {metric.label}
              </p>

              <p className="mt-2 text-2xl font-semibold">

                {metric.value.toLocaleString('en-GB')}

              </p>

            </div>

          ))}

        </div>

      )}

      {!readiness && !error && !loading && (

        <p className="text-sm text-app-muted">
          Select Test connection to verify the backend
          and retrieve operational data.
        </p>

      )}

    </section>
  )
}