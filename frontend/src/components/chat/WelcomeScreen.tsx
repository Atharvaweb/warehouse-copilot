import {
  BrainCircuit,
  PackageSearch,
  AlertTriangle,
  Truck,
  FileSearch,
  ArrowUpRight,
} from 'lucide-react'


interface WelcomeScreenProps {
  disabled: boolean
  onPrompt: (message: string) => void
}


const suggestions = [

  {
    title: 'Inventory availability',
    description: 'Investigate available cable tray stock.',
    prompt: 'Show inventory for SYN-CT-00176.',
    icon: PackageSearch,
  },

  {
    title: 'Stock discrepancies',
    description: 'Identify unresolved critical discrepancies.',
    prompt: 'Show unresolved critical discrepancies.',
    icon: AlertTriangle,
  },

  {
    title: 'Order delay risk',
    description: 'Investigate historical delivery risk.',
    prompt: 'Predict delay risk for order SYN-CO-00005021.',
    icon: Truck,
  },

  {
    title: 'Operating procedures',
    description: 'Retrieve supporting warehouse SOPs.',
    prompt: 'Explain SOP-INV-002.',
    icon: FileSearch,
  },

]


export default function WelcomeScreen({
  disabled,
  onPrompt,
}: WelcomeScreenProps) {

  return (

    <div className="mx-auto flex w-full max-w-3xl flex-col items-center px-5 py-12 md:py-20">

      <div className="mb-6 rounded-2xl border border-blue-500/20 bg-blue-500/10 p-5">

        <BrainCircuit
          size={42}
          className="text-blue-400"
        />

      </div>

      <h1 className="text-center text-3xl font-semibold tracking-tight md:text-4xl">

        What would you like to investigate?

      </h1>

      <p className="mt-4 max-w-xl text-center text-sm leading-relaxed text-app-muted">

        Explore inventory, stock movements, operational
        discrepancies, order risks and warehouse
        procedures through one intelligent workspace.

      </p>

      <div className="mt-10 grid w-full gap-3 sm:grid-cols-2">

        {suggestions.map((suggestion) => {

          const Icon = suggestion.icon

          return (

            <button
              key={suggestion.title}
              disabled={disabled}
              onClick={() =>
                onPrompt(suggestion.prompt)
              }
              className="group rounded-xl border border-app-border bg-app-surface p-5 text-left transition-colors hover:border-blue-500/50 hover:bg-app-elevated disabled:opacity-50"
            >

              <div className="mb-4 flex items-center justify-between">

                <Icon
                  size={22}
                  className="text-blue-400"
                />

                <ArrowUpRight
                  size={16}
                  className="text-app-subtle group-hover:text-blue-400"
                />

              </div>

              <p className="text-sm font-medium">

                {suggestion.title}

              </p>

              <p className="mt-2 text-xs leading-relaxed text-app-muted">

                {suggestion.description}

              </p>

            </button>

          )
        })}

      </div>

    </div>
  )
}