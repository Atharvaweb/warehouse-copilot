import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  PieChart,
  Pie,
  Cell,
} from 'recharts'

import ChartCard from './ChartCard'

import type {
  DashboardResponse,
} from '../../types/api'


interface DashboardChartsProps {
  data: DashboardResponse
}


const orderColours: Record<string, string> = {

  PARTIALLY_DISPATCHED: '#3b82f6',

  OPEN: '#f59e0b',

  DELIVERED: '#22c55e',

  DISPATCHED: '#64748b',
}


const inventoryColours: Record<string, string> = {

  AVAILABLE: '#22c55e',

  QUALITY_HOLD: '#f59e0b',

  DAMAGED: '#ef4444',

  QUARANTINED: '#8b5cf6',
}


const tooltipStyle = {

  backgroundColor: '#0f172a',

  border: '1px solid #334155',

  borderRadius: '10px',

  color: '#f1f5f9',

  fontSize: '12px',
}


function formatLabel(value: string) {

  return value
    .toLowerCase()
    .replaceAll('_', ' ')
    .replace(/\b\w/g, (char) => char.toUpperCase())
}


function formatPercent(value: number | null) {

  return value === null
    ? 'N/A'
    : `${value.toFixed(2)}%`
}


export default function DashboardCharts({
  data,
}: DashboardChartsProps) {

  const orderData = data.order_statuses.map(
    (item) => ({

      name: formatLabel(item.status),

      count: item.order_count,

      colour: orderColours[item.status] ?? '#64748b',
    }),
  )


  const inventoryData = data.inventory_statuses.map(
    (item) => ({

      name: formatLabel(item.stock_status),

      count: item.inventory_positions,

      colour:
        inventoryColours[item.stock_status]
        ?? '#64748b',
    }),
  )


  const discrepancyData = data.discrepancies.map(
    (item) => ({

      severity: formatLabel(item.severity),

      resolved: item.resolved,

      unresolved: item.unresolved,
    }),
  )


  const delivery = data.delivery_performance

  const hasDeliveryData =
    delivery.matured_orders > 0 &&
    delivery.on_time_delivery_rate !== null &&
    delivery.late_or_incomplete_rate !== null


  return (

    <div className="grid min-w-0 gap-5 xl:grid-cols-2">

      <ChartCard
        title="Order fulfilment distribution"
        description="Current order status across the selected warehouse scope."
      >

        <div className="h-72">

          <ResponsiveContainer
            width="100%"
            height="100%"
            minWidth={0}
          >

            <BarChart
              data={orderData}
              layout="vertical"
              margin={{
                top: 5,
                right: 15,
                left: 15,
                bottom: 5,
              }}
            >

              <CartesianGrid
                stroke="#293548"
                strokeDasharray="3 3"
                horizontal={false}
              />

              <XAxis
                type="number"
                stroke="#64748b"
                tick={{ fontSize: 11 }}
                allowDecimals={false}
              />

              <YAxis
                type="category"
                dataKey="name"
                width={125}
                stroke="#94a3b8"
                tick={{ fontSize: 11 }}
                axisLine={false}
                tickLine={false}
              />

              <Tooltip
                contentStyle={tooltipStyle}
                itemStyle={{ color: '#f1f5f9' }}
                cursor={{ fill: '#1e293b' }}
              />

              <Bar
                dataKey="count"
                name="Orders"
                radius={[0, 5, 5, 0]}
                maxBarSize={32}
              >

                {orderData.map((item) => (

                  <Cell
                    key={item.name}
                    fill={item.colour}
                  />

                ))}

              </Bar>

            </BarChart>

          </ResponsiveContainer>

        </div>

      </ChartCard>


      <ChartCard
        title="Inventory status distribution"
        description="Positive-stock inventory positions, not material quantities."
      >

        <div className="h-64">

          <ResponsiveContainer
            width="100%"
            height="100%"
            minWidth={0}
          >

            <PieChart>

              <Pie
                data={inventoryData}
                dataKey="count"
                nameKey="name"
                innerRadius={62}
                outerRadius={94}
                paddingAngle={2}
                stroke="none"
              >

                {inventoryData.map((item) => (

                  <Cell
                    key={item.name}
                    fill={item.colour}
                  />

                ))}

              </Pie>

              <Tooltip
                contentStyle={tooltipStyle}
                itemStyle={{ color: '#f1f5f9' }}
              />

            </PieChart>

          </ResponsiveContainer>

        </div>

        <div className="grid grid-cols-2 gap-3">

          {inventoryData.map((item) => (

            <div
              key={item.name}
              className="flex items-center gap-2 text-xs"
            >

              <span
                className="h-2.5 w-2.5 shrink-0 rounded-full"
                style={{
                  backgroundColor: item.colour,
                }}
              />

              <span className="flex-1 text-app-muted">
                {item.name}
              </span>

              <span className="font-medium">
                {item.count.toLocaleString('en-GB')}
              </span>

            </div>

          ))}

        </div>

      </ChartCard>


      <ChartCard
        title="Stock discrepancy severity"
        description="Resolved and unresolved discrepancies by severity."
      >

        <div className="h-72">

          <ResponsiveContainer
            width="100%"
            height="100%"
            minWidth={0}
          >

            <BarChart data={discrepancyData}>

              <CartesianGrid
                stroke="#293548"
                strokeDasharray="3 3"
                vertical={false}
              />

              <XAxis
                dataKey="severity"
                stroke="#94a3b8"
                tick={{ fontSize: 11 }}
              />

              <YAxis
                stroke="#64748b"
                tick={{ fontSize: 11 }}
                allowDecimals={false}
              />

              <Tooltip
                contentStyle={tooltipStyle}
                itemStyle={{ color: '#f1f5f9' }}
                cursor={{ fill: '#1e293b' }}
              />

              <Legend />

              <Bar
                dataKey="resolved"
                name="Resolved"
                stackId="discrepancies"
                fill="#22c55e"
                maxBarSize={50}
              />

              <Bar
                dataKey="unresolved"
                name="Unresolved"
                stackId="discrepancies"
                fill="#f59e0b"
                radius={[5, 5, 0, 0]}
                maxBarSize={50}
              />

            </BarChart>

          </ResponsiveContainer>

        </div>

      </ChartCard>


      <ChartCard
        title="Historical delivery performance"
        description="Calculated using orders whose deadlines fall within the observed dataset period."
      >

        <div className="grid grid-cols-2 gap-4">

          <div className="rounded-xl bg-app-background p-4">

            <p className="text-xs text-app-muted">
              On-time delivery
            </p>

            <p className="mt-2 text-3xl font-semibold text-app-success">

              {formatPercent(
                delivery.on_time_delivery_rate,
              )}

            </p>

          </div>

          <div className="rounded-xl bg-app-background p-4">

            <p className="text-xs text-app-muted">
              Late or incomplete
            </p>

            <p className="mt-2 text-3xl font-semibold text-app-danger">

              {formatPercent(
                delivery.late_or_incomplete_rate,
              )}

            </p>

          </div>

        </div>

        {hasDeliveryData && (

          <div
            className="mt-5 flex h-4 overflow-hidden rounded-full bg-app-border"
            aria-label="Historical delivery performance distribution"
          >

            <div
              className="bg-app-success"
              style={{
                width: `${delivery.on_time_delivery_rate}%`,
              }}
            />

            <div
              className="bg-app-danger"
              style={{
                width: `${delivery.late_or_incomplete_rate}%`,
              }}
            />

          </div>

        )}

        <div className="mt-6 space-y-3">

          {[
            {
              name: 'Matured orders',
              value: delivery.matured_orders,
            },
            {
              name: 'On-time orders',
              value: delivery.on_time_orders,
            },
            {
              name: 'Late or incomplete orders',
              value: delivery.late_or_incomplete_orders,
            },
            {
              name: 'Censored orders excluded',
              value: delivery.censored_orders,
            },
          ].map((item) => (

            <div
              key={item.name}
              className="flex justify-between gap-3 border-b border-app-border pb-3 text-sm"
            >

              <span className="text-app-muted">
                {item.name}
              </span>

              <span className="font-medium">

                {item.value.toLocaleString('en-GB')}

              </span>

            </div>

          ))}

        </div>

        <p className="mt-4 text-xs text-app-muted">

          Observed through:{' '}

          {new Date(
            delivery.observed_through,
          ).toLocaleDateString('en-GB', {
            timeZone: 'UTC',
          })}

        </p>

      </ChartCard>

    </div>
  )
}