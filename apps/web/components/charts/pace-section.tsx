import { QualiVsRaceChart } from '@/components/charts/quali-vs-race-chart'
import { StatCard } from '@/components/ui/stat-card'
import { group } from '@/lib/page-summary'
import type { PaceResponse } from '@/lib/types'

interface PaceSectionProps {
  pace: PaceResponse
  entity: 'driver' | 'constructor'
  color?: string
}

const position = (value: number | null) => (value === null ? '—' : value.toFixed(2))

export function PaceSection({ pace, entity, color }: PaceSectionProps) {
  const { overall } = pace
  const seasons = pace.seasons.map(({ year, avgQualiPosition, avgRacePosition }) => ({
    year,
    avgQualiPosition,
    avgRacePosition,
  }))
  const charted = seasons.filter((s) => s.avgQualiPosition !== null && s.avgRacePosition !== null)
  const hasAverage = overall && overall.qualiCount + overall.raceCount > 0
  if (!hasAverage && charted.length < 2) return null

  const entries = entity === 'driver' ? 'starts' : 'car entries'
  return (
    <div>
      <h2 className="mb-4">Qualifying vs race</h2>
      {hasAverage && (
        <>
          <div className="grid gap-4 sm:grid-cols-2">
            <StatCard
              label="Average qualifying"
              value={position(overall.avgQualiPosition)}
              description={`From ${group(overall.qualiCount)} qualifying results`}
              color={color}
            />
            <StatCard
              label="Average finish"
              value={position(overall.avgRacePosition)}
              description={`From ${group(overall.raceCount)} classified finishes in ${group(overall.starts)} ${entries}`}
              color={color}
            />
          </div>
          <p className="text-muted-foreground mt-2 mb-4 text-xs">
            {entity === 'constructor' && 'Every car counts, not just the best one. '}
            Retirements have no finishing position and are left out of the average finish.
          </p>
        </>
      )}
      <QualiVsRaceChart seasons={seasons} color={color} />
    </div>
  )
}
