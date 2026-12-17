'use client'

import { useMemo } from 'react'
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { NEUTRAL, axisProps, gridProps, lineCursor } from '@/lib/chart-theme'
import { teamColorOf } from '@/lib/utils'
import { RaceEventLegend, raceEventBands } from './race-event-bands'
import type { ChartBands } from '@/lib/race-conditions'
import { DriverToggles, useDriverToggles } from './driver-toggles'
import type { ChartDriverLaps } from '@/lib/types'

interface LapTimesChartProps {
  bands?: ChartBands | null
  drivers: ChartDriverLaps[]
}

function formatSeconds(s: number): string {
  const minutes = Math.floor(s / 60)
  const secs = s % 60
  if (minutes > 0) {
    return `${minutes}:${secs.toFixed(3).padStart(6, '0')}`
  }
  return secs.toFixed(3)
}

function CustomTooltip({
  active,
  payload,
  label,
}: {
  active?: boolean
  payload?: Array<{ value: number; dataKey: string; color: string }>
  label?: number
}) {
  if (!active || !payload?.length) return null

  const validEntries = payload.filter((p) => p.value != null)
  if (validEntries.length === 0) return null

  return (
    <div className="chart-tooltip">
      <p className="text-muted-foreground mb-1 text-xs">Lap {label}</p>
      {validEntries.map((entry) => (
        <div key={entry.dataKey} className="flex items-center gap-2">
          <span
            className="inline-block size-2.5 rounded-full"
            style={{ backgroundColor: entry.color }}
          />
          <span className="text-sm">{entry.dataKey}</span>
          <span className="text-muted-foreground ml-auto pl-3 text-sm tabular-nums">
            {formatSeconds(entry.value)}
          </span>
        </div>
      ))}
    </div>
  )
}

export function LapTimesChart({ drivers, bands }: LapTimesChartProps) {
  const [enabledDrivers, toggleDriver] = useDriverToggles(drivers, 5)

  const { data, activeDrivers, yDomain } = useMemo(() => {
    const activeDrivers = drivers.filter((d) => enabledDrivers.has(d.driver.ref))
    const maxLap = Math.max(...activeDrivers.flatMap((d) => d.laps.map((l) => l.lapNumber)), 0)

    const allTimes: number[] = []
    const data: Record<string, number | null>[] = []
    for (let lap = 1; lap <= maxLap; lap++) {
      const row: Record<string, number | null> = { lap }
      for (const d of activeDrivers) {
        const l = d.laps.find((x) => x.lapNumber === lap)
        const t = l?.timeMs != null ? l.timeMs / 1000 : null
        row[d.driver.lastName] = t
        if (t != null) allTimes.push(t)
      }
      data.push(row)
    }

    let yDomain: [number, number] = [0, 1]
    if (allTimes.length > 0) {
      const min = Math.min(...allTimes)
      const max = Math.max(...allTimes)
      const padding = (max - min) * 0.05 || 1
      yDomain = [Math.floor(min - padding), Math.ceil(max + padding)]
    }

    return { data, activeDrivers, yDomain }
  }, [drivers, enabledDrivers])

  if (drivers.length === 0) {
    return <p className="text-muted-foreground text-sm">No lap time data available.</p>
  }

  return (
    <div className="space-y-4">
      <DriverToggles drivers={drivers} enabled={enabledDrivers} onToggle={toggleDriver} />

      {data.length > 0 && (
        <div className="h-[28rem] w-full" role="img" aria-label="Lap times chart">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data} margin={{ left: 10, right: 20, top: 10, bottom: 20 }}>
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
                domain={yDomain}
                {...axisProps}
                tickLine={{ stroke: NEUTRAL }}
                axisLine={{ stroke: NEUTRAL }}
                tickFormatter={(v) => formatSeconds(v)}
                width={65}
                label={{
                  value: 'Lap time',
                  angle: -90,
                  position: 'insideLeft',
                  offset: 5,
                  fontSize: 12,
                  fill: NEUTRAL,
                }}
              />
              {raceEventBands(bands ?? null)}
              <Tooltip content={<CustomTooltip />} cursor={lineCursor} />
              {activeDrivers.map((d) => (
                <Line
                  key={d.driver.ref}
                  type="monotone"
                  dataKey={d.driver.lastName}
                  stroke={teamColorOf(d.constructor.color)}
                  strokeWidth={1.5}
                  dot={false}
                  connectNulls={false}
                  animationDuration={400}
                />
              ))}
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}

      <RaceEventLegend bands={bands} />
    </div>
  )
}
