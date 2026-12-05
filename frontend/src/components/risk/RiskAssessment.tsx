import {
  Activity,
  AlertTriangle,
  Clock,
  ShieldAlert,
} from 'lucide-react'

import type { Evidence } from '../../types/api'


interface RiskAssessmentProps {
  evidence: Evidence
}


function asRecord(
  value: unknown,
): Record<string, unknown> {

  if (
    typeof value === 'object' &&
    value !== null &&
    !Array.isArray(value)
  ) {
    return value as Record<string, unknown>
  }

  return {}
}


function asNumber(value: unknown): number | null {

  if (
    typeof value !== 'number' &&
    typeof value !== 'string'
  ) {
    return null
  }

  if (
    typeof value === 'string' &&
    !value.trim()
  ) {
    return null
  }

  const result = Number(value)

  return Number.isFinite(result)
    ? result
    : null
}


function asRatio(value: unknown): number | null {

  const number = asNumber(value)

  return number !== null &&
    number >= 0 &&
    number <= 1
    ? number
    : null
}


function formatPercent(value: unknown) {

  const number = asRatio(value)

  return number === null
    ? 'N/A'
    : `${(number * 100).toFixed(2)}%`
}


function formatNumber(
  value: unknown,
  decimals = 0,
) {

  const number = asNumber(value)

  return number === null
    ? 'N/A'
    : number.toFixed(decimals)
}


function formatDate(value: unknown) {

  if (typeof value !== 'string') {
    return 'Not available'
  }

  const date = new Date(value)

  return Number.isNaN(date.getTime())
    ? 'Not available'
    : date.toLocaleString('en-GB', {
        timeZone: 'UTC',
      }) + ' UTC'
}


const riskColours: Record<string, string> = {

  LOW: '#22c55e',

  MEDIUM: '#eab308',

  HIGH: '#f59e0b',

  CRITICAL: '#ef4444',
}


export default function RiskAssessment({
  evidence,
}: RiskAssessmentProps) {

  const content = evidence.content

  const prediction = asRecord(content.prediction)

  const snapshot = asRecord(content.snapshot)

  const order = asRecord(content.order)

  const score = asRatio(
    prediction.delay_probability,
  )

  const riskLevel =
    typeof prediction.risk_level === 'string'
      ? prediction.risk_level.toUpperCase()
      : 'UNKNOWN'

  const colour =
    riskColours[riskLevel] ?? '#64748b'

  const orderNumber =
    typeof order.call_off_number === 'string'
      ? order.call_off_number
      : evidence.reference

  const indicators = Array.isArray(
    content.operational_indicators,
  )
    ? content.operational_indicators
    : []


  if (score === null) {

    return (

      <div className="rounded-xl border border-app-border bg-app-surface p-4 text-sm text-app-muted">

        Risk score unavailable in the returned evidence.
        Inspect the underlying source data.

      </div>
    )
  }


  return (

    <section className="rounded-xl border border-app-border bg-app-surface p-4">

      <div className="flex items-center gap-2">

        <Activity
          size={19}
          className="text-blue-400"
        />

        <h3 className="text-sm font-semibold">

          Order delay risk assessment

        </h3>

      </div>

      <p className="mt-2 break-all text-xs text-app-muted">

        {orderNumber}

      </p>


      <div className="mx-auto mt-5 max-w-64">

        <svg
          viewBox="0 0 260 150"
          className="w-full"
          role="img"
          aria-label={`Model risk score ${(score * 100).toFixed(2)} percent`}
        >

          <path
            d="M 30 125 A 100 100 0 0 1 230 125"
            fill="none"
            stroke="#293548"
            strokeWidth="18"
            strokeLinecap="round"
          />

          <path
            d="M 30 125 A 100 100 0 0 1 230 125"
            fill="none"
            stroke={colour}
            strokeWidth="18"
            strokeLinecap="round"
            pathLength="100"
            strokeDasharray={`${score * 100} 100`}
            opacity={score === 0 ? 0 : 1}
          />

          <text
            x="130"
            y="95"
            fill="#f1f5f9"
            textAnchor="middle"
            fontSize="32"
            fontWeight="600"
          >

            {(score * 100).toFixed(2)}%

          </text>

          <text
            x="130"
            y="116"
            fill="#94a3b8"
            textAnchor="middle"
            fontSize="12"
          >

            Model risk score

          </text>

          <text
            x="25"
            y="148"
            fill="#94a3b8"
            fontSize="10"
          >
            0%
          </text>

          <text
            x="215"
            y="148"
            fill="#94a3b8"
            fontSize="10"
          >
            100%
          </text>

        </svg>

        <div
          className="mt-3 flex items-center justify-center gap-2 rounded-lg border px-3 py-2 text-sm font-semibold"
          style={{
            color: colour,
            borderColor: `${colour}55`,
            backgroundColor: `${colour}12`,
          }}
        >

          <ShieldAlert size={17} />

          {riskLevel} RISK

        </div>

      </div>


      <div className="mt-6 grid grid-cols-2 gap-3">

        {[
          {
            label: 'Decision threshold',
            value: formatPercent(
              prediction.decision_threshold,
            ),
          },
          {
            label: 'Hours to deadline',
            value: formatNumber(
              snapshot.hours_until_deadline,
              1,
            ),
          },
          {
            label: 'Quality-held lines',
            value: formatNumber(
              snapshot.quality_hold_line_count,
            ),
          },
          {
            label: 'Warehouse task backlog',
            value: formatNumber(
              snapshot.warehouse_task_backlog,
            ),
          },
          {
            label: 'Blocked picking tasks',
            value: formatNumber(
              snapshot.blocked_picking_tasks,
            ),
          },
          {
            label: 'Model version',
            value:
              typeof prediction.model_version === 'string'
                ? prediction.model_version
                : 'N/A',
          },
        ].map((item) => (

          <div
            key={item.label}
            className="rounded-lg border border-app-border bg-app-background p-3"
          >

            <p className="text-[11px] text-app-muted">

              {item.label}

            </p>

            <p className="mt-2 text-lg font-semibold">

              {item.value}

            </p>

          </div>

        ))}

      </div>


      <div className="mt-6 space-y-4">

        <h4 className="text-xs font-semibold uppercase tracking-wider text-app-muted">

          Operational progress

        </h4>

        {[
          {
            name: 'Allocation',
            value: snapshot.allocation_ratio,
          },
          {
            name: 'Picking',
            value: snapshot.picking_ratio,
          },
          {
            name: 'Dispatch',
            value: snapshot.dispatch_ratio,
          },
          {
            name: 'Stock coverage',
            value: snapshot.stock_coverage_ratio,
          },
        ].map((metric) => {

          const ratio = asRatio(metric.value)

          return (

            <div key={metric.name}>

              <div className="mb-2 flex justify-between gap-2 text-xs">

                <span className="text-app-muted">
                  {metric.name}
                </span>

                <span>
                  {formatPercent(metric.value)}
                </span>

              </div>

              {ratio !== null && (

                <div className="h-2 overflow-hidden rounded-full bg-app-border">

                  <div
                    className="h-full rounded-full"
                    style={{
                      width: `${ratio * 100}%`,
                      backgroundColor:
                        ratio >= 0.9
                          ? '#22c55e'
                          : '#f59e0b',
                    }}
                  />

                </div>

              )}

            </div>
          )
        })}

      </div>


      {indicators.length > 0 && (

        <div className="mt-6 space-y-3">

          <h4 className="text-xs font-semibold uppercase tracking-wider text-app-muted">

            Operational indicators

          </h4>

          {indicators.map((item, index) => {

            const indicator = asRecord(item)

            const label =
              typeof item === 'string'
                ? item
                : typeof indicator.indicator === 'string'
                  ? indicator.indicator
                  : null

            if (!label) {
              return null
            }

            return (

              <div
                key={index}
                className="flex items-start gap-2 rounded-lg bg-amber-500/5 p-3 text-xs text-app-muted"
              >

                <AlertTriangle
                  size={15}
                  className="shrink-0 text-app-warning"
                />

                {label.replaceAll('_', ' ')}

              </div>
            )
          })}

        </div>

      )}


      <div className="mt-6 space-y-3 border-t border-app-border pt-4 text-xs">

        <div className="flex items-center gap-2 text-app-muted">

          <Clock size={14} />

          Historical prediction snapshot

        </div>

        <p>
          {formatDate(snapshot.snapshot_at)}
        </p>

        <p className="text-app-muted">

          Required delivery deadline

        </p>

        <p>
          {formatDate(order.required_delivery_at)}
        </p>

      </div>


      <div className="mt-5 rounded-lg border border-amber-500/20 bg-amber-500/5 p-3 text-[11px] leading-relaxed text-amber-300">

        Historical synthetic prediction. The model risk
        score is not a calibrated probability. Operational
        indicators describe observed conditions and do
        not establish causal explanations.

      </div>

    </section>
  )
}