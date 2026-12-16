import { Suspense } from 'react'
import Link from 'next/link'
import { api } from '@/lib/api'
import type {
  RecordsResponse,
  DriverRecordEntry,
  ConstructorRecordEntry,
  PointsSystem,
} from '@/lib/types'
import { Skeleton } from '@/components/ui/skeleton'
import { RecordsExplorer, type ExplorerEra } from '@/components/records/records-explorer'
import { DriverAvatar } from '@/components/ui/driver-avatar'
import { Breadcrumbs } from '@/components/layout/breadcrumbs'
import { PageHero } from '@/components/ui/page-hero'
import { Panel, PanelContent, PanelHeader, PanelTitle } from '@/components/ui/panel'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { PositionBadge } from '@/components/ui/position-badge'
import { FadeIn, StaggerList, StaggerItem } from '@/components/ui/motion'
import { FanRankingLinks } from '@/components/records/fan-ranking-links'
import { RecordsTabs } from './records-tabs'
import { buildMetadata } from '@/lib/seo'
import { RECORD_RANKINGS, rankingHref } from '@/lib/seo-landing'

export const metadata = buildMetadata({
  title: 'F1 Records: Most Wins, Poles, Podiums & Titles',
  description:
    'All-time Formula 1 records: most wins, pole positions, podiums, fastest laps, championships and race starts, for drivers and constructors.',
  path: '/records',
})

function DriverRecordTable({
  title,
  entries,
  label,
}: {
  title: string
  entries: DriverRecordEntry[]
  label: string
}) {
  return (
    <Panel>
      <PanelHeader>
        <PanelTitle className="text-base">{title}</PanelTitle>
      </PanelHeader>
      <PanelContent>
        <Table aria-label={title}>
          <TableHeader>
            <TableRow>
              <TableHead className="w-12">#</TableHead>
              <TableHead>Driver</TableHead>
              <TableHead className="text-right">{label}</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {entries.map((entry, idx) => (
              <TableRow key={entry.driver.ref}>
                <TableCell>
                  <PositionBadge position={idx + 1} size="sm" />
                </TableCell>
                <TableCell>
                  <Link
                    href={`/drivers/${entry.driver.ref}`}
                    className="inline-flex items-center gap-2"
                  >
                    <DriverAvatar
                      firstName={entry.driver.firstName}
                      lastName={entry.driver.lastName}
                    />
                    <span className="hover:text-primary font-medium transition-colors">
                      {entry.driver.firstName} {entry.driver.lastName}
                    </span>
                  </Link>
                </TableCell>
                <TableCell className="font-data text-right tabular-nums">{entry.count}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </PanelContent>
    </Panel>
  )
}

function ConstructorRecordTable({
  title,
  entries,
  label,
}: {
  title: string
  entries: ConstructorRecordEntry[]
  label: string
}) {
  return (
    <Panel>
      <PanelHeader>
        <PanelTitle className="text-base">{title}</PanelTitle>
      </PanelHeader>
      <PanelContent>
        <Table aria-label={title}>
          <TableHeader>
            <TableRow>
              <TableHead className="w-12">#</TableHead>
              <TableHead>Constructor</TableHead>
              <TableHead className="text-right">{label}</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {entries.map((entry, idx) => (
              <TableRow key={entry.constructor.ref}>
                <TableCell>
                  <PositionBadge position={idx + 1} size="sm" />
                </TableCell>
                <TableCell>
                  <Link
                    href={`/constructors/${entry.constructor.ref}`}
                    className="inline-flex items-center gap-2"
                  >
                    {entry.constructor.color && (
                      <span
                        className="inline-block size-3"
                        style={{ backgroundColor: entry.constructor.color }}
                      />
                    )}
                    <span className="hover:text-primary font-medium transition-colors">
                      {entry.constructor.name}
                    </span>
                  </Link>
                </TableCell>
                <TableCell className="font-data text-right tabular-nums">{entry.count}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </PanelContent>
    </Panel>
  )
}

function settledOr<T>(result: PromiseSettledResult<T>, fallback: T): T {
  return result.status === 'fulfilled' ? result.value : fallback
}

export default async function RecordsPage() {
  const records = (await api.records()) as RecordsResponse

  const [systems, driverNationalities, constructorNationalities, seasons] =
    await Promise.allSettled([
      api.pointsSystems(),
      api.drivers.nationalities(),
      api.constructors.nationalities(),
      api.seasons.list(),
    ])

  const eras: ExplorerEra[] = settledOr(systems, { systems: [] as PointsSystem[] }).systems.map(
    (system) => ({ id: system.id, label: system.label, era: system.era }),
  )

  return (
    <div className="space-y-6">
      <Breadcrumbs items={[{ label: 'Home', href: '/' }, { label: 'Records' }]} />

      <FadeIn>
        <PageHero title="All-time records" />
      </FadeIn>

      <RecordsTabs
        driversContent={
          <StaggerList className="grid gap-6 md:grid-cols-2 [&>*]:min-w-0">
            <StaggerItem>
              <DriverRecordTable
                title="Most championships"
                entries={records.drivers.mostChampionships}
                label="Titles"
              />
            </StaggerItem>
            <StaggerItem>
              <DriverRecordTable
                title="Most race wins"
                entries={records.drivers.mostWins}
                label="Wins"
              />
            </StaggerItem>
            <StaggerItem>
              <DriverRecordTable
                title="Most podiums"
                entries={records.drivers.mostPodiums}
                label="Podiums"
              />
            </StaggerItem>
            <StaggerItem>
              <DriverRecordTable
                title="Most pole positions"
                entries={records.drivers.mostPoles}
                label="Poles"
              />
            </StaggerItem>
            <StaggerItem>
              <DriverRecordTable
                title="Most fastest laps"
                entries={records.drivers.mostFastestLaps}
                label="Fastest laps"
              />
            </StaggerItem>
            <StaggerItem>
              <DriverRecordTable
                title="Most race starts"
                entries={records.drivers.mostStarts}
                label="Starts"
              />
            </StaggerItem>
          </StaggerList>
        }
        constructorsContent={
          <StaggerList className="grid gap-6 md:grid-cols-2 [&>*]:min-w-0">
            <StaggerItem>
              <ConstructorRecordTable
                title="Most championships"
                entries={records.constructors.mostChampionships}
                label="Titles"
              />
            </StaggerItem>
            <StaggerItem>
              <ConstructorRecordTable
                title="Most race wins"
                entries={records.constructors.mostWins}
                label="Wins"
              />
            </StaggerItem>
          </StaggerList>
        }
        exploreContent={
          <Suspense fallback={<Skeleton className="h-96 w-full" />}>
            <RecordsExplorer
              eras={eras}
              years={settledOr(seasons, { data: [] }).data.map((season) => season.year)}
              driverNationalities={
                settledOr(driverNationalities, { nationalities: [] }).nationalities
              }
              constructorNationalities={
                settledOr(constructorNationalities, { nationalities: [] }).nationalities
              }
            />
          </Suspense>
        }
      />

      <FanRankingLinks title="Questions fans ask" />

      <nav aria-labelledby="full-rankings-heading" className="space-y-3">
        <h2 id="full-rankings-heading">Full all-time rankings</h2>
        <ul className="flex flex-wrap gap-2">
          {RECORD_RANKINGS.map((ranking) => (
            <li key={rankingHref(ranking)}>
              <Link
                href={rankingHref(ranking)}
                prefetch={false}
                className="border-hairline bg-surface-1 hover:bg-surface-2 focus-ring block border px-3 py-1.5 text-sm transition-colors"
              >
                {ranking.title}
              </Link>
            </li>
          ))}
        </ul>
      </nav>
    </div>
  )
}
