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
import {
  axisProps,
  gridProps,
  sideColor,
  tooltipContentStyle,
  tooltipLabelStyle,
} from '@/lib/chart-theme'
import { endLabel, endLabelMargin, lastIndexWhere } from '@/components/charts/end-label'

interface ComparisonChartProps {
  driver1Name: string
  driver2Name: string
  driver1Seasons: { year: number; points: number }[]
  driver2Seasons: { year: number; points: number }[]
  color1?: string
  color2?: string
}

export function ComparisonChart({
  driver1Name,
  driver2Name,
  driver1Seasons,
  driver2Seasons,
  color1 = sideColor('a'),
  color2 = sideColor('b'),
}: ComparisonChartProps) {
  const yearSet = new Set([
    ...driver1Seasons.map((s) => s.year),
    ...driver2Seasons.map((s) => s.year),
  ])
  const years = Array.from(yearSet).sort((a, b) => a - b)

  const d1Map = new Map(driver1Seasons.map((s) => [s.year, s.points]))
  const d2Map = new Map(driver2Seasons.map((s) => [s.year, s.points]))

  const data = years.map((year) => ({
    year,
    [driver1Name]: d1Map.get(year) ?? null,
    [driver2Name]: d2Map.get(year) ?? null,
  }))

  if (data.length === 0) return null

  const last1 = lastIndexWhere(data, (row) => row[driver1Name] !== null)
  const last2 = lastIndexWhere(data, (row) => row[driver2Name] !== null)
  const end1 = d1Map.get(years[last1]) ?? 0
  const end2 = d2Map.get(years[last2]) ?? 0

  return (
    <div className="h-72 w-full" role="img" aria-label="Driver comparison points chart">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart
          data={data}
          margin={{ left: 0, right: endLabelMargin(driver1Name, driver2Name), top: 12, bottom: 5 }}
        >
          <CartesianGrid {...gridProps} />
          <XAxis dataKey="year" {...axisProps} />
          <YAxis {...axisProps} width={50} />
          <Tooltip
            contentStyle={tooltipContentStyle}
            labelStyle={tooltipLabelStyle}
            labelFormatter={(label) => `${label} season`}
          />
          <Line
            type="monotone"
            dataKey={driver1Name}
            stroke={color1}
            strokeWidth={2.5}
            dot={{ r: 3, strokeWidth: 0 }}
            activeDot={{ r: 6, strokeWidth: 2, stroke: 'var(--background)' }}
            connectNulls
            label={endLabel(driver1Name, color1, last1, end1 >= end2 ? 'above' : 'below')}
          />
          <Line
            type="monotone"
            dataKey={driver2Name}
            stroke={color2}
            strokeWidth={2.5}
            dot={{ r: 3, strokeWidth: 0 }}
            activeDot={{ r: 6, strokeWidth: 2, stroke: 'var(--background)' }}
            connectNulls
            label={endLabel(driver2Name, color2, last2, end2 > end1 ? 'above' : 'below')}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}
