import {
  useEffect,
  useState,
} from 'react'

import {
  Warehouse,
  Package,
  Boxes,
  ClipboardList,
  MapPin,
  ArrowLeftRight,
  AlertTriangle,
  AlertCircle,
  RefreshCw,
  LoaderCircle,
  Info,
  Clock,
  CheckCircle2,
} from 'lucide-react'

import {
  warehouseAPI,
  APIError,
} from '../api/client'

import type {
  DashboardResponse,
} from '../types/api'

import MetricCard from '../components/dashboard/MetricCard'

import DashboardCharts from '../components/dashboard/DashboardCharts'

import ChartCard from '../components/dashboard/ChartCard'


const warehouses = [

  {
    label: 'All warehouses',
    value: '',
  },

  {
    label: 'Westbridge Logistics Centre',
    value: 'SYN-WH-001',
  },

  {
    label: 'Northfield Engineering Warehouse',
    value: 'SYN-WH-002',
  },

  {
    label: 'Severn Materials Distribution Centre',
    value: 'SYN-WH-003',
  },
]


type DashboardState =
  | { status: 'loading' }
  | { status: 'success'; data: DashboardResponse }
  | { status: 'error'; message: string }


export default function DashboardPage() {

  const [warehouse, setWarehouse] =
    useState('')

  const [refreshKey, setRefreshKey] =
    useState(0)

  const [state, setState] =
    useState<DashboardState>({
      status: 'loading',
    })


  useEffect(() => {

    const controller = new AbortController()

    warehouseAPI
      .getDashboard(
        warehouse || undefined,
        controller.signal,
      )
      .then((result) => {

        if (controller.signal.aborted) {
          return
        }

        if (result.status !== 'success') {

          setState({
            status: 'error',
            message:
              'No dashboard data is available for this warehouse scope.',
          })

          return
        }

        setState({
          status: 'success',
          data: result,
        })
      })
      .catch((error: unknown) => {

        if (controller.signal.aborted) {
          return
        }

        setState({

          status: 'error',

          message: error instanceof APIError
            ? error.message
            : 'Unable to retrieve dashboard data.',
        })
      })

    return () => controller.abort()

  }, [warehouse, refreshKey])


  function changeWarehouse(value: string) {

    setState({ status: 'loading' })

    setWarehouse(value)

    setRefreshKey((previous) => previous + 1)
  }


  function refreshDashboard() {

    setState({ status: 'loading' })

    setRefreshKey((previous) => previous + 1)
  }


  const data =
    state.status === 'success'
      ? state.data
      : null


  return (

    <main className="min-w-0 flex-1 overflow-y-auto">

      <div className="mx-auto max-w-[1500px] space-y-6 p-5 md:p-8">

        <header className="flex flex-wrap items-start justify-between gap-5">

          <div>

            <p className="mb-2 text-xs font-medium uppercase tracking-wider text-blue-400">

              Operational analytics

            </p>

            <h1 className="text-2xl font-semibold tracking-tight md:text-3xl">

              Warehouse operations overview

            </h1>

            <p className="mt-2 text-sm text-app-muted">

              Monitor inventory, fulfilment,
              stock control and delivery performance.

            </p>

          </div>

          <div className="flex flex-wrap items-center gap-3">

            <select
              value={warehouse}
              onChange={(event) =>
                changeWarehouse(event.target.value)
              }
              aria-label="Filter dashboard by warehouse"
              className="max-w-full rounded-lg border border-app-border bg-app-surface px-3 py-2.5 text-sm"
            >

              {warehouses.map((item) => (

                <option
                  key={item.value}
                  value={item.value}
                >

                  {item.label}

                </option>

              ))}

            </select>

            <button
              onClick={refreshDashboard}
              disabled={state.status === 'loading'}
              className="flex items-center gap-2 rounded-lg border border-app-border bg-app-surface px-4 py-2.5 text-sm hover:bg-app-elevated disabled:opacity-50"
            >

              <RefreshCw
                size={16}
                className={
                  state.status === 'loading'
                    ? 'animate-spin'
                    : ''
                }
              />

              Refresh

            </button>

          </div>

        </header>


        <div className="flex items-start gap-3 rounded-xl border border-blue-500/20 bg-blue-500/5 p-4 text-sm text-app-muted">

          <Info
            size={19}
            className="shrink-0 text-blue-400"
          />

          <p>

            This dashboard describes historical synthetic
            warehouse operations. It does not display
            live employer or customer data.

          </p>

        </div>


        {state.status === 'loading' && (

          <div
            role="status"
            className="flex min-h-64 flex-col items-center justify-center gap-4 rounded-xl border border-app-border bg-app-surface"
          >

            <LoaderCircle
              size={32}
              className="animate-spin text-blue-400"
            />

            <p className="text-sm text-app-muted">

              Retrieving operational metrics...

            </p>

          </div>

        )}


        {state.status === 'error' && (

          <div
            role="alert"
            className="rounded-xl border border-red-500/30 bg-red-500/5 p-6"
          >

            <div className="flex items-center gap-3 text-red-400">

              <AlertCircle size={22} />

              <h2 className="font-medium">
                Dashboard unavailable
              </h2>

            </div>

            <p className="mt-3 text-sm text-app-muted">
              {state.message}
            </p>

            <button
              onClick={refreshDashboard}
              className="mt-4 rounded-lg bg-app-primary px-4 py-2 text-sm text-white"
            >

              Try again

            </button>

          </div>

        )}


        {data && (

          <>

            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">

              <MetricCard
                label="Warehouses"
                value={data.overview.warehouses}
                icon={Warehouse}
                description="Selected operational scope"
              />

              <MetricCard
                label="Material SKUs"
                value={data.overview.material_skus}
                icon={Package}
                description="Distinct material identifiers"
              />

              <MetricCard
                label="Storage locations"
                value={data.overview.storage_locations}
                icon={MapPin}
                description="Warehouse storage positions"
              />

              <MetricCard
                label="Customer orders"
                value={data.overview.customer_orders}
                icon={ClipboardList}
                description="Historical call-off orders"
              />

              <MetricCard
                label="Inventory positions"
                value={data.overview.inventory_positions}
                icon={Boxes}
                description={`${data.overview.positive_stock_positions.toLocaleString('en-GB')} positive-stock positions`}
              />

              <MetricCard
                label="Stock movements"
                value={data.overview.stock_movements}
                icon={ArrowLeftRight}
                description="Recorded movement transactions"
              />

              <MetricCard
                label="Unresolved discrepancies"
                value={data.overview.unresolved_discrepancies}
                icon={AlertTriangle}
                description={`Of ${data.overview.stock_discrepancies.toLocaleString('en-GB')} recorded discrepancies`}
              />

              <MetricCard
                label="Critical discrepancies"
                value={data.overview.unresolved_critical_discrepancies}
                icon={AlertCircle}
                critical
                description="Unresolved critical exceptions"
              />

            </div>


            <DashboardCharts data={data} />


            <ChartCard
              title="Picking task performance"
              description="Historical warehouse picking task counts by status."
            >

              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">

                {data.picking_tasks.map((task) => (

                  <div
                    key={task.status}
                    className="rounded-xl border border-app-border bg-app-background p-5"
                  >

                    <div className="flex items-center gap-2">

                      {task.status === 'COMPLETED' ? (

                        <CheckCircle2
                          size={17}
                          className="text-app-success"
                        />

                      ) : (

                        <AlertCircle
                          size={17}
                          className="text-app-warning"
                        />

                      )}

                      <span className="text-sm text-app-muted">

                        {task.status.replaceAll('_', ' ')}

                      </span>

                    </div>

                    <p className="mt-3 text-2xl font-semibold">

                      {task.task_count.toLocaleString('en-GB')}

                    </p>

                  </div>

                ))}

              </div>

            </ChartCard>


            <section className="rounded-xl border border-app-border bg-app-surface p-5">

              <h2 className="flex items-center gap-2 font-semibold">

                <Info
                  size={18}
                  className="text-blue-400"
                />

                Interpretation notes

              </h2>

              <ul className="mt-4 list-disc space-y-2 pl-5 text-sm text-app-muted">

                {data.interpretation_notes.map(
                  (note, index) => (

                    <li key={index}>
                      {note}
                    </li>

                  ),
                )}

              </ul>

            </section>


            <footer className="flex flex-wrap items-center justify-between gap-3 pb-3 text-xs text-app-muted">

              <span className="flex items-center gap-2">

                <Clock size={14} />

                Dashboard service execution:{' '}

                {(data.execution_ms / 1000).toFixed(3)} s

              </span>

              <span>

                Source: PostgreSQL · Synthetic dataset

              </span>

            </footer>

          </>

        )}

      </div>

    </main>
  )
}