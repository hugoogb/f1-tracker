import Link from 'next/link'
import { FAN_RANKINGS, fanRankingHref, type FanRankingSlug } from '@/lib/fan-rankings'

export function FanRankingLinks({ title, current }: { title: string; current?: FanRankingSlug }) {
  return (
    <nav aria-labelledby="fan-rankings-heading" className="space-y-3">
      <h2 id="fan-rankings-heading">{title}</h2>
      <ul className="flex flex-wrap gap-2">
        {FAN_RANKINGS.filter((ranking) => ranking.slug !== current).map((ranking) => (
          <li key={ranking.slug}>
            <Link
              href={fanRankingHref(ranking)}
              prefetch={false}
              className="border-hairline bg-surface-1 hover:bg-surface-2 focus-ring block border px-3 py-1.5 text-sm transition-colors"
            >
              {ranking.title}
            </Link>
          </li>
        ))}
        {current && (
          <li>
            <Link
              href="/records"
              className="text-primary focus-ring block px-3 py-1.5 text-sm hover:underline"
            >
              All records and filters
            </Link>
          </li>
        )}
      </ul>
    </nav>
  )
}
