import Link from 'next/link'
import { api } from '@/lib/api'

export async function SeasonRankBadge({ year }: { year: number }) {
  let data
  try {
    data = await api.bestSeasons.season(year)
  } catch {
    return null
  }
  const { season, rankedSeasons } = data
  if (season.rank === null) return null

  return (
    <Link
      href="/best-seasons"
      className="skew-tag border-hairline-strong hover:border-primary focus-ring font-data inline-block border px-2.5 py-0.5 text-xs transition-colors"
      title={`Competitiveness score ${season.score.total.toFixed(1)} / 100`}
    >
      <span className="inline-flex items-center gap-1.5">
        <span className="tabular-nums">
          #{season.rank} of {rankedSeasons} best seasons
        </span>
        <span className="text-muted-foreground tabular-nums">
          · {season.score.total.toFixed(1)}
        </span>
      </span>
    </Link>
  )
}
