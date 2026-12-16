import Link from 'next/link'
import { notFound } from 'next/navigation'
import { api, isNotFound } from '@/lib/api'
import type {
  Constructor,
  ConstructorSeasonSummary,
  Driver,
  LineageResponse,
  PaceResponse,
} from '@/lib/types'
import { CountryFlag } from '@/components/ui/country-flag'
import { DriverAvatar } from '@/components/ui/driver-avatar'
import { Breadcrumbs } from '@/components/layout/breadcrumbs'
import { Panel, PanelContent } from '@/components/ui/panel'
import { StatCard } from '@/components/ui/stat-card'
import { ConstructorSeasonHistoryTable } from '@/components/constructors/season-history-table'
import { CareerPointsChart } from '@/components/charts/career-points-chart'
import { PaceSection } from '@/components/charts/pace-section'
import { FadeIn, StaggerList, StaggerItem, MotionCard } from '@/components/ui/motion'
import { LineageTimeline } from '@/components/constructors/lineage-timeline'
import { JsonLd } from '@/components/seo/json-ld'
import { organizationSchema } from '@/lib/structured-data'
import { buildMetadata, SITE_DESCRIPTION } from '@/lib/seo'
import { FavouriteButton } from '@/components/favourites/favourite-button'
import { buttonVariants } from '@/components/ui/button-variants'
import { PageHero } from '@/components/ui/page-hero'
import { compareHref } from '@/lib/compare-prefill'
import { RecordVisit } from '@/components/layout/record-visit'
import { PageSummary } from '@/components/ui/page-summary'
import { constructorSummary } from '@/lib/page-summary'
import { pairHref, pairsFor } from '@/lib/curated-comparisons'
import { constructorNationalityHref, findConstructorNationalityPage } from '@/lib/seo-landing'
import { WhereNext } from '@/components/layout/where-next'
import { liveryStyle } from '@/lib/livery'

interface ConstructorDetail extends Constructor {
  stats: {
    total_entries: number
    wins: number
    podiums: number
    total_points: number
  }
}

export function generateStaticParams() {
  return []
}

export async function generateMetadata({ params }: { params: Promise<{ ref: string }> }) {
  const { ref } = await params
  let constructor: ConstructorDetail
  try {
    constructor = (await api.constructors.get(ref)) as ConstructorDetail
  } catch {
    return buildMetadata({
      title: 'Constructor',
      description: SITE_DESCRIPTION,
      path: `/constructors/${ref}`,
      noindex: true,
    })
  }

  const { total_entries: entries, wins, podiums, total_points: points } = constructor.stats
  return buildMetadata({
    title: `${constructor.name} F1 Team: Stats, Wins & History`,
    description:
      `${constructor.name}'s complete Formula 1 record: ${entries} race entries, ${wins} wins, ` +
      `${podiums} podiums and ${points} championship points, season by season with the full driver roster.`,
    path: `/constructors/${ref}`,
    image: `/constructors/${ref}/opengraph-image`,
    imageAlt: `${constructor.name}: Formula 1 record`,
  })
}

export default async function ConstructorDetailPage({
  params,
}: {
  params: Promise<{ ref: string }>
}) {
  const { ref } = await params

  const [constructorResult, seasonsResult, rosterResult, lineageResult, paceResult] =
    await Promise.allSettled([
      api.constructors.get(ref) as Promise<ConstructorDetail>,
      api.constructors.seasons(ref) as Promise<{ seasons: ConstructorSeasonSummary[] }>,
      api.constructors.roster(ref) as Promise<{ year: number | null; drivers: Driver[] }>,
      api.constructors.lineage(ref) as Promise<LineageResponse>,
      api.constructors.pace(ref) as Promise<PaceResponse>,
    ])

  if (constructorResult.status === 'rejected') {
    if (isNotFound(constructorResult.reason)) notFound()
    throw constructorResult.reason
  }
  const constructor = constructorResult.value
  const seasons = seasonsResult.status === 'fulfilled' ? seasonsResult.value.seasons : []
  const roster = rosterResult.status === 'fulfilled' ? rosterResult.value : null
  const lineage = lineageResult.status === 'fulfilled' ? lineageResult.value : null
  const pace = paceResult.status === 'fulfilled' ? paceResult.value : null
  const nationalityPage = findConstructorNationalityPage(constructor.nationality)

  const teamColor = constructor.color ?? undefined
  const latestYear = seasons.reduce<number | null>(
    (y, s) => (y === null || s.year > y ? s.year : y),
    null,
  )

  return (
    <div className="space-y-8" style={liveryStyle(constructor.color)}>
      <JsonLd
        data={organizationSchema({
          name: constructor.name,
          path: `/constructors/${ref}`,
          nationality: constructor.nationality,
        })}
      />
      <Breadcrumbs
        items={[
          { label: 'Home', href: '/' },
          { label: 'Constructors', href: '/constructors' },
          { label: constructor.name },
        ]}
      />

      <RecordVisit
        href={`/constructors/${ref}`}
        label={constructor.name}
        kind="constructor"
        color={constructor.color}
      />
      <PageHero
        livery={constructor.color}
        title={constructor.name}
        tags={
          constructor.nationality && (
            <span className="text-muted-foreground inline-flex items-center gap-1.5 text-sm">
              <CountryFlag code={constructor.countryCode} />
              {constructor.nationality}
            </span>
          )
        }
        actions={
          <>
            <FavouriteButton
              type="constructor"
              entityRef={ref}
              name={constructor.name}
              detail={constructor.nationality}
              countryCode={constructor.countryCode}
              color={constructor.color}
              size="icon"
            />
            <Link
              href={compareHref('constructor', ref, constructor.name)}
              className={buttonVariants({ variant: 'livery', size: 'lg' })}
            >
              Compare
            </Link>
          </>
        }
      />

      <PageSummary
        text={constructorSummary({
          name: constructor.name,
          nationality: constructor.nationality,
          stats: constructor.stats,
          seasons,
          currentYear: new Date().getUTCFullYear(),
        })}
      />

      <StaggerList className="grid grid-cols-2 gap-4 md:grid-cols-3">
        <StaggerItem className="col-span-full">
          <StatCard label="Wins" value={constructor.stats.wins} color={teamColor} featured />
        </StaggerItem>
        <StaggerItem>
          <StatCard label="Races" value={constructor.stats.total_entries} color={teamColor} />
        </StaggerItem>
        <StaggerItem>
          <StatCard label="Podiums" value={constructor.stats.podiums} color={teamColor} />
        </StaggerItem>
        <StaggerItem>
          <StatCard label="Points" value={constructor.stats.total_points} color={teamColor} />
        </StaggerItem>
      </StaggerList>

      {lineage && lineage.entries.length > 1 && (
        <FadeIn>
          <LineageTimeline entries={lineage.entries} />
        </FadeIn>
      )}

      {roster && roster.year && roster.drivers.length > 0 && (
        <FadeIn>
          <div>
            <h2 className="mb-4">Drivers ({roster.year})</h2>
            <StaggerList className="grid gap-3 sm:grid-cols-2 md:grid-cols-3">
              {roster.drivers.map((d) => (
                <StaggerItem key={d.ref}>
                  <Link href={`/drivers/${d.ref}`}>
                    <MotionCard>
                      <Panel className="hover:bg-surface-2 transition-colors">
                        <PanelContent className="flex items-center gap-3 px-4 py-3">
                          <DriverAvatar
                            firstName={d.firstName}
                            lastName={d.lastName}
                            size="md"
                            teamColor={teamColor}
                          />
                          <div>
                            <p className="text-sm font-medium">
                              {d.firstName} {d.lastName}
                            </p>
                            <div className="text-muted-foreground flex items-center gap-2 text-xs">
                              {d.code && <span className="font-data">{d.code}</span>}
                              {d.nationality && (
                                <span className="inline-flex items-center gap-1">
                                  <CountryFlag code={d.countryCode} size={12} />
                                  {d.nationality}
                                </span>
                              )}
                            </div>
                          </div>
                        </PanelContent>
                      </Panel>
                    </MotionCard>
                  </Link>
                </StaggerItem>
              ))}
            </StaggerList>
          </div>
        </FadeIn>
      )}

      {pace && (
        <FadeIn>
          <PaceSection pace={pace} entity="constructor" color={teamColor} />
        </FadeIn>
      )}

      <FadeIn>
        <div>
          <h2 className="mb-4">Season history</h2>
          <CareerPointsChart
            seasons={seasons.map((s) => ({ year: s.year, points: s.points }))}
            color={teamColor}
          />
          <ConstructorSeasonHistoryTable seasons={seasons} />
        </div>
      </FadeIn>
      <WhereNext
        links={[
          ...pairsFor('constructors', ref)
            .slice(0, 3)
            .map((pair) => ({
              label: pair.label,
              href: pairHref('constructors', pair),
            })),
          ...(nationalityPage
            ? [
                {
                  label: `${nationalityPage.label} F1 teams`,
                  href: constructorNationalityHref(nationalityPage),
                },
              ]
            : []),
          {
            label: 'Compare head to head',
            href: compareHref('constructor', ref, constructor.name),
            description: `${constructor.name} against any team in history`,
          },
          ...(latestYear
            ? [
                {
                  label: `${latestYear} in-season comparison`,
                  href: `/seasons/${latestYear}/compare?type=constructors&a=${ref}`,
                  description: 'Round by round against a rival that year',
                },
                {
                  label: `${latestYear} season`,
                  href: `/seasons/${latestYear}`,
                },
              ]
            : []),
        ]}
      />
    </div>
  )
}
