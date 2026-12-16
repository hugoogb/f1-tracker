import type { ReactNode } from 'react'
import Link from 'next/link'
import { Breadcrumbs } from '@/components/layout/breadcrumbs'
import { FanRankingLinks } from '@/components/records/fan-ranking-links'
import { PageHero } from '@/components/ui/page-hero'
import { PageSummary } from '@/components/ui/page-summary'
import { Panel, PanelContent } from '@/components/ui/panel'
import { PositionBadge } from '@/components/ui/position-badge'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { Tag } from '@/components/ui/tag'
import {
  fanDriverName,
  fanRaceHref,
  fanRaceName,
  fanRankingSummary,
  formatFanValue,
  omissionNote,
  type FanRaceRef,
  type FanRanking,
  type FanRankingSlug,
  type FanRecordResponse,
  type FanRecordRow,
} from '@/lib/fan-rankings'

interface Column {
  head: string
  numeric?: boolean
  cell: (row: FanRecordRow) => ReactNode
}

function RaceLink({ race }: { race?: FanRaceRef }) {
  if (!race) return null
  return (
    <Link
      href={fanRaceHref(race)}
      prefetch={false}
      className="hover:text-primary transition-colors"
    >
      {fanRaceName(race)}
    </Link>
  )
}

const STREAK_COLUMNS: Column[] = [
  { head: 'Missed', numeric: true, cell: (row) => row.missedRaces },
  { head: 'First race', cell: (row) => <RaceLink race={row.firstRace} /> },
  {
    head: 'Last race',
    cell: (row) => (
      <span className="inline-flex items-center gap-2">
        <RaceLink race={row.lastRace} />
        {row.active && <Tag>Active</Tag>}
      </span>
    ),
  },
]

const WIN_COLUMNS: Column[] = [{ head: 'Race', cell: (row) => <RaceLink race={row.race} /> }]

const COLUMNS: Record<FanRankingSlug, Column[]> = {
  'most-podiums-without-a-win': [
    { head: 'Starts', numeric: true, cell: (row) => row.starts },
    { head: 'First podium', cell: (row) => <RaceLink race={row.firstRace} /> },
    { head: 'Last podium', cell: (row) => <RaceLink race={row.lastRace} /> },
  ],
  'most-starts-before-first-win': [
    { head: 'First start', cell: (row) => <RaceLink race={row.firstRace} /> },
    { head: 'First win', cell: (row) => <RaceLink race={row.race} /> },
  ],
  'longest-winning-streak': STREAK_COLUMNS,
  'longest-podium-streak': STREAK_COLUMNS,
  'longest-points-streak': STREAK_COLUMNS,
  'youngest-race-winners': WIN_COLUMNS,
  'oldest-race-winners': WIN_COLUMNS,
  'best-pole-to-win-conversion': [
    { head: 'Wins from pole', numeric: true, cell: (row) => row.wins },
    { head: 'Poles', numeric: true, cell: (row) => row.poles },
  ],
}

const NUMERIC = 'font-data text-right tabular-nums'

export function FanRankingView({ ranking, res }: { ranking: FanRanking; res: FanRecordResponse }) {
  const columns = COLUMNS[ranking.slug]
  return (
    <div className="space-y-6">
      <Breadcrumbs
        items={[
          { label: 'Home', href: '/' },
          { label: 'Records', href: '/records' },
          { label: ranking.title },
        ]}
      />
      <PageHero title={ranking.title} />
      <PageSummary text={fanRankingSummary(res)} />

      <Panel>
        <PanelContent>
          <Table aria-label={ranking.title}>
            <TableHeader>
              <TableRow>
                <TableHead className="w-12">#</TableHead>
                <TableHead>Driver</TableHead>
                <TableHead className="text-right">{res.label}</TableHead>
                {columns.map((column) => (
                  <TableHead key={column.head} className={column.numeric ? 'text-right' : ''}>
                    {column.head}
                  </TableHead>
                ))}
              </TableRow>
            </TableHeader>
            <TableBody>
              {res.data.map((row) => (
                <TableRow key={row.driver.ref}>
                  <TableCell>
                    <PositionBadge position={row.rank} size="sm" />
                  </TableCell>
                  <TableCell>
                    <Link
                      href={`/drivers/${row.driver.ref}`}
                      prefetch={false}
                      className="hover:text-primary font-medium transition-colors"
                    >
                      {fanDriverName(row)}
                    </Link>
                  </TableCell>
                  <TableCell className={NUMERIC}>{formatFanValue(row, res.format)}</TableCell>
                  {columns.map((column) => (
                    <TableCell key={column.head} className={column.numeric ? NUMERIC : ''}>
                      {column.cell(row)}
                    </TableCell>
                  ))}
                </TableRow>
              ))}
            </TableBody>
          </Table>
          <div className="text-muted-foreground mt-3 max-w-prose space-y-2 text-xs">
            {res.omitted.map((omission) => (
              <p key={omission.driver.ref}>{omissionNote(omission)}</p>
            ))}
            {res.notes.map((note) => (
              <p key={note}>{note}</p>
            ))}
          </div>
        </PanelContent>
      </Panel>

      <FanRankingLinks title="More fan questions" current={ranking.slug} />
    </div>
  )
}
