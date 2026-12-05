import type { LucideIcon } from 'lucide-react'

interface MetricCardProps {
  label: string
  value: number
  icon: LucideIcon
  description?: string
  critical?: boolean
}

export default function MetricCard({
  label,
  value,
  icon: Icon,
  description,
  critical = false,
}: MetricCardProps) {

  return (
    <article className="rounded-xl border border-app-border bg-app-surface p-5">

      <div className="mb-4 flex items-center justify-between gap-3">

        <p className="text-sm text-app-muted">
          {label}
        </p>

        <div className={`rounded-lg p-2 ${
          critical
            ? 'bg-red-500/10 text-red-400'
            : 'bg-blue-500/10 text-blue-400'
        }`}>

          <Icon size={19} />

        </div>

      </div>

      <p className={`text-3xl font-semibold tracking-tight ${
        critical ? 'text-red-400' : 'text-app-text'
      }`}>

        {value.toLocaleString('en-GB')}

      </p>

      {description && (
        <p className="mt-2 text-xs text-app-muted">
          {description}
        </p>
      )}

    </article>
  )
}