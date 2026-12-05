import type { ReactNode } from 'react'

interface ChartCardProps {
  title: string
  description?: string
  children: ReactNode
}

export default function ChartCard({
  title,
  description,
  children,
}: ChartCardProps) {

  return (
    <section className="min-w-0 rounded-xl border border-app-border bg-app-surface p-5">

      <h2 className="text-base font-semibold">
        {title}
      </h2>

      {description && (
        <p className="mt-2 text-xs leading-relaxed text-app-muted">
          {description}
        </p>
      )}

      <div className="mt-5">
        {children}
      </div>

    </section>
  )
}