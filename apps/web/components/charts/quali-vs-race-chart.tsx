'use client'

import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { SERIES, axisProps, gridProps } from '@/lib/chart-theme'
import { endLabel, endLabelMargin } from '@/components/charts/end-label'
import type { PaceSeason } from '@/lib/types'

function CustomTooltip({
  active,
  payload,
  label,
}: {
  active?: boolean
  payload?: Array<{ name: string; value: number; color: string }>
  label?: string
}) {
  if (!active || !payload?.length) return null

  const qualiEntry = payload.find((p) => p.name === 'Qualifying')
  const raceEntry = payload.find((p) => p.name === 'Race')

  return (
    <div className="chart-tooltip">
      <p className="text-sm font-medium">{label} season</p>
      {qualiEntry && (
        <p className="text-muted-foreground mt-0.5 text-sm tabular-nums">
          <span
            className="mr-1.5 inline-block size-2 rounded-full"
            style={{ backgroundColor: qualiEntry.color }}
          />
          Avg quali: P{qualiEntry.value.toFixed(1)}
        </p>
      )}
      {raceEntry && (
        <p className="text-muted-foreground text-sm tabular-nums">
          <span
            className="mr-1.5 inline-block size-2 rounded-full"
            style={{ backgroundColor: raceEntry.color }}
          />
          Avg race: P{raceEntry.value.toFixed(1)}
        </p>
      )}
      {qualiEntry && raceEntry && (
        <p className="text-muted-foreground mt-1 text-xs">
          {raceEntry.value < qualiEntry.value
            ? `Gains ${(qualiEntry.value - raceEntry.value).toFixed(1)} positions on avg`
            : raceEntry.value > qualiEntry.value
              ? `Loses ${(raceEntry.value - qualiEntry.value).toFixed(1)} positions on avg`
              : 'No position change on avg'}
        </p>
      )}
    </div>
  )
}

interface QualiVsRaceChartProps {
  seasons: Pick<PaceSeason, 'year' | 'avgQualiPosition' | 'avgRacePosition'>[]
  color?: string
}

export function QualiVsRaceChart({ seasons, color = SERIES[0] }: QualiVsRaceChartProps) {
  const data = seasons
    .filter((s) => s.avgQualiPosition !== null && s.avgRacePosition !== null)
    .map((s) => ({
      year: s.year,
      quali: s.avgQualiPosition,
      race: s.avgRacePosition,
    }))

  if (data.length < 2) return null

  const raceColor = SERIES[1]
  const lastIndex = data.length - 1
  const qualiAhead = (data[lastIndex].quali ?? 0) <= (data[lastIndex].race ?? 0)

  return (
    <div className="h-72 w-full" role="img" aria-label="Qualifying vs race pace chart">
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart
          data={data}
          margin={{ left: 0, right: endLabelMargin('Qualifying', 'Race'), top: 12, bottom: 5 }}
        >
          <defs>
            <linearGradient id="qualiRaceGradient" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={color} stopOpacity={0.1} />
              <stop offset="100%" stopColor={color} stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid {...gridProps} />
          <XAxis dataKey="year" {...axisProps} />
          <YAxis
            reversed
            {...axisProps}
            tickFormatter={(v) => `P${v}`}
            width={45}
            allowDecimals={false}
            domain={[
              (min: number) => Math.max(1, Math.floor(min)),
              (max: number) => Math.ceil(max) + 1,
            ]}
          />
          <Tooltip content={<CustomTooltip />} />
          <Area
            type="monotone"
            dataKey="quali"
            stroke="none"
            fill="url(#qualiRaceGradient)"
            legendType="none"
            tooltipType="none"
          />
          <Line
            type="monotone"
            dataKey="quali"
            stroke={color}
            strokeWidth={2}
            dot={{ r: 3, fill: color }}
            name="Qualifying"
            connectNulls
            label={endLabel('Qualifying', color, lastIndex, qualiAhead ? 'above' : 'below')}
          />
          <Line
            type="monotone"
            dataKey="race"
            stroke={raceColor}
            strokeWidth={2}
            dot={{ r: 3, fill: raceColor }}
            name="Race"
            connectNulls
            label={endLabel('Race', raceColor, lastIndex, qualiAhead ? 'below' : 'above')}
          />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  )
}
