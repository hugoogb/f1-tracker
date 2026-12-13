import Link from 'next/link'

import { Panel } from '@/components/ui/panel'

export interface ExploreTile {
  eyebrow: string
  title: string
  teaser: string
  href: string
  accent?: string | null
}

export function ExploreGrid({ tiles }: { tiles: ExploreTile[] }) {
  return (
    <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
      {tiles.map((tile) => (
        <li key={tile.href}>
          <Link href={tile.href} className="group focus-ring block h-full">
            <Panel
              accent={tile.accent}
              className="group-hover:bg-surface-2 h-full justify-between gap-6 px-5 transition-colors"
            >
              <div className="space-y-2">
                <p className="label">{tile.eyebrow}</p>
                <p className="display text-3xl">{tile.title}</p>
              </div>
              <p className="text-muted-foreground text-sm">{tile.teaser}</p>
            </Panel>
          </Link>
        </li>
      ))}
    </ul>
  )
}
