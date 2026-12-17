import type { ReactNode } from 'react'
import { ReferenceArea } from 'recharts'
import { lapRanges, type ChartBands } from '@/lib/race-conditions'
import type { ConditionsPeriod } from '@/lib/types'

type BandKind = ConditionsPeriod['kind'] | 'rain'

const BAND_STYLE: Record<BandKind, { fill: string; label: string }> = {
  sc: { fill: 'color-mix(in oklab, var(--flag-sc) 18%, transparent)', label: 'Safety car' },
  vsc: {
    fill: 'color-mix(in oklab, var(--flag-sc) 9%, transparent)',
    label: 'Virtual safety car',
  },
  red: { fill: 'color-mix(in oklab, var(--flag-red) 18%, transparent)', label: 'Red flag' },
  rain: { fill: 'color-mix(in oklab, var(--rain) 14%, transparent)', label: 'Rain' },
}

const LEGEND_ORDER: BandKind[] = ['sc', 'vsc', 'red', 'rain']

function band(kind: BandKind, start: number, end: number): ReactNode {
  return (
    <ReferenceArea
      key={`${kind}-${start}-${end}`}
      x1={start - 0.5}
      x2={end + 0.5}
      fill={BAND_STYLE[kind].fill}
      stroke="none"
      ifOverflow="hidden"
    />
  )
}

export function raceEventBands(bands: ChartBands | null): ReactNode[] {
  if (!bands) return []
  return [
    ...lapRanges(bands.rainLaps).map(([start, end]) => band('rain', start, end)),
    ...bands.periods.map((p) => band(p.kind, p.startLap, p.endLap)),
  ]
}

export function RaceEventLegend({ bands }: { bands?: ChartBands | null }) {
  if (!bands) return null
  const present = new Set<BandKind>(bands.periods.map((p) => p.kind))
  if (bands.rainLaps.length > 0) present.add('rain')
  const kinds = LEGEND_ORDER.filter((k) => present.has(k))
  if (kinds.length === 0) return null
  return (
    <ul className="text-muted-foreground flex flex-wrap gap-x-4 gap-y-1 text-xs">
      {kinds.map((kind) => (
        <li key={kind} className="flex items-center gap-1.5">
          <span
            className="border-hairline inline-block h-3 w-4 border"
            style={{ backgroundColor: BAND_STYLE[kind].fill }}
          />
          {BAND_STYLE[kind].label}
        </li>
      ))}
    </ul>
  )
}
