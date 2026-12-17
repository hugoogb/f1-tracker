'use client'

import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { NEUTRAL, SERIES, axisProps, gridProps, lineCursor } from '@/lib/chart-theme'
import { RaceEventLegend, raceEventBands } from './race-event-bands'
import type { ConditionsWeatherLap } from '@/lib/types'

interface WeatherChartProps {
  byLap: Pick<ConditionsWeatherLap, 'lap' | 'air' | 'track'>[]
  rainLaps: number[]
}

const SERIES_LINES = [
  { key: 'air', label: 'Air', color: SERIES[0] },
  { key: 'track', label: 'Track', color: SERIES[1] },
] as const

function WeatherTooltip({
  active,
  payload,
  label,
}: {
  active?: boolean
  payload?: Array<{ value: number | null; dataKey: string; color: string }>
  label?: number
}) {
  if (!active || !payload?.length) return null
  return (
    <div className="chart-tooltip">
      <p className="text-muted-foreground mb-1 text-xs">Lap {label}</p>
      {payload
        .filter((p) => p.value != null)
        .map((p) => (
          <div key={p.dataKey} className="flex items-center gap-2">
            <span
              className="inline-block size-2.5 rounded-full"
              style={{ backgroundColor: p.color }}
            />
            <span className="text-sm capitalize">{p.dataKey}</span>
            <span className="text-muted-foreground ml-auto pl-3 text-sm tabular-nums">
              {p.value}°C
            </span>
          </div>
        ))}
    </div>
  )
}

export function WeatherChart({ byLap, rainLaps }: WeatherChartProps) {
  if (byLap.length === 0) return null
  const bands = { periods: [], rainLaps }
  return (
    <div className="space-y-3">
      <div className="h-72 w-full" role="img" aria-label="Air and track temperature by lap">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={byLap} margin={{ left: 10, right: 20, top: 10, bottom: 20 }}>
            <CartesianGrid {...gridProps} />
            <XAxis
              dataKey="lap"
              type="number"
              domain={[1, 'dataMax']}
              {...axisProps}
              tickLine={{ stroke: NEUTRAL }}
              axisLine={{ stroke: NEUTRAL }}
              label={{
                value: 'Lap number',
                position: 'insideBottom',
                offset: -10,
                fontSize: 12,
                fill: NEUTRAL,
              }}
            />
            <YAxis
              type="number"
              domain={['dataMin - 2', 'dataMax + 2']}
              allowDecimals={false}
              {...axisProps}
              tickLine={{ stroke: NEUTRAL }}
              axisLine={{ stroke: NEUTRAL }}
              tickFormatter={(v) => `${Math.round(v)}°`}
              width={45}
            />
            {raceEventBands(bands)}
            <Tooltip content={<WeatherTooltip />} cursor={lineCursor} />
            {SERIES_LINES.map((s) => (
              <Line
                key={s.key}
                type="monotone"
                dataKey={s.key}
                stroke={s.color}
                strokeWidth={1.5}
                dot={false}
                connectNulls
                animationDuration={400}
              />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>
      <ul className="text-muted-foreground flex flex-wrap gap-x-4 gap-y-1 text-xs">
        {SERIES_LINES.map((s) => (
          <li key={s.key} className="flex items-center gap-1.5">
            <span className="inline-block h-0.5 w-4" style={{ backgroundColor: s.color }} />
            {s.label}
          </li>
        ))}
      </ul>
      <RaceEventLegend bands={bands} />
    </div>
  )
}
