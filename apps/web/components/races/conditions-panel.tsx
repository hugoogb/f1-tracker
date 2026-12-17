import Link from 'next/link'
import { Panel } from '@/components/ui/panel'
import { StatCard } from '@/components/ui/stat-card'
import { Tag } from '@/components/ui/tag'
import { lapRanges } from '@/lib/race-conditions'
import { teamColorOf } from '@/lib/utils'
import type { ConditionsMessage, ConditionsWeather } from '@/lib/types'
import { WeatherChart } from './weather-chart'

const KIND_LABEL: Record<string, string> = {
  safety_car: 'Safety car',
  red_flag: 'Red flag',
  chequered: 'Chequered',
  no_action: 'No action',
  penalty: 'Penalty',
  investigation: 'Investigation',
  incident: 'Incident',
}

const KIND_CLASS: Record<string, string> = {
  safety_car: 'border-transparent bg-flag-sc text-background',
  red_flag: 'border-transparent bg-flag-red text-background',
}

function kindLabel(kind: string): string {
  return KIND_LABEL[kind] ?? kind.replace(/_/g, ' ')
}

function range(min: number | null, max: number | null): string {
  if (min === null || max === null) return '–'
  const lo = Math.round(min)
  const hi = Math.round(max)
  return lo === hi ? `${lo}°C` : `${lo}–${hi}°C`
}

function rainText(rainLaps: number[]): string {
  if (rainLaps.length === 0) return 'No rain recorded'
  const spans = lapRanges(rainLaps).map(([a, b]) => (a === b ? `${a}` : `${a}–${b}`))
  return `Rain recorded on lap${rainLaps.length > 1 ? 's' : ''} ${spans.join(', ')}`
}

function ConditionsLog({ messages }: { messages: ConditionsMessage[] }) {
  if (messages.length === 0) {
    return <p className="text-muted-foreground text-sm">No race control messages recorded.</p>
  }
  return (
    <ul className="divide-hairline border-hairline divide-y border">
      {messages.map((m, i) => (
        <li key={i} className="flex flex-wrap items-center gap-x-3 gap-y-1 px-3 py-2 text-sm">
          <span className="text-muted-foreground w-10 shrink-0 tabular-nums">
            {m.lap !== null ? `L${m.lap}` : ''}
          </span>
          <Tag variant="outline" className={KIND_CLASS[m.kind]}>
            {kindLabel(m.kind)}
          </Tag>
          <span className="min-w-0 flex-1">{m.message}</span>
          {m.drivers.map((d) => (
            <Link
              key={d.ref}
              href={`/drivers/${d.ref}`}
              className="focus-ring hover:bg-surface-2 border-hairline inline-flex items-center gap-1.5 border px-1.5 py-0.5 text-xs transition-colors"
            >
              <span
                className="inline-block size-2 rounded-full"
                style={{ backgroundColor: teamColorOf(d.color) }}
              />
              {d.code ?? d.lastName}
            </Link>
          ))}
        </li>
      ))}
    </ul>
  )
}

export function ConditionsPanel({
  weather,
  messages,
}: {
  weather: ConditionsWeather | null
  messages: ConditionsMessage[]
}) {
  return (
    <div className="space-y-8">
      {weather && (
        <section className="space-y-4">
          <h3 className="text-sm font-medium">Weather</h3>
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <StatCard label="Air" value={range(weather.airMin, weather.airMax)} />
            <StatCard label="Track" value={range(weather.trackMin, weather.trackMax)} />
            <StatCard
              label="Humidity"
              value={weather.humidityAvg === null ? '–' : `${Math.round(weather.humidityAvg)}%`}
            />
            <StatCard
              label="Wind max"
              value={weather.windMax === null ? '–' : `${weather.windMax.toFixed(1)} m/s`}
            />
          </div>
          <p className="text-muted-foreground text-sm">{rainText(weather.rainLaps)}</p>
          <Panel className="p-4">
            <WeatherChart
              byLap={weather.byLap.map(({ lap, air, track }) => ({ lap, air, track }))}
              rainLaps={weather.rainLaps}
            />
          </Panel>
        </section>
      )}
      <section className="space-y-3">
        <h3 className="text-sm font-medium">Race control</h3>
        <ConditionsLog messages={messages} />
      </section>
    </div>
  )
}
