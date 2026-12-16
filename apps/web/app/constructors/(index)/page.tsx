import Link from 'next/link'
import { Suspense } from 'react'
import { api } from '@/lib/api'
import type { Constructor, PaginatedResponse } from '@/lib/types'
import { CountryFlag } from '@/components/ui/country-flag'
import { PageHero } from '@/components/ui/page-hero'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { Pagination } from '@/components/pagination'
import { NationalityLinks } from '@/components/nationality/nationality-links'
import { ListFilter } from '@/components/list-filter'
import { FadeIn } from '@/components/ui/motion'
import { FavouriteButton } from '@/components/favourites/favourite-button'
import { buildListMetadata } from '@/lib/seo'
import { CONSTRUCTOR_NATIONALITY_PAGES, constructorNationalityHref } from '@/lib/seo-landing'

export async function generateMetadata({
  searchParams,
}: {
  searchParams: Promise<{ page?: string; nationality?: string }>
}) {
  const { page, nationality } = await searchParams
  return buildListMetadata(
    {
      title: 'F1 Teams: Every Formula 1 Constructor Since 1950',
      description:
        'Every Formula 1 constructor in the history of the championship, filterable by nationality, with wins, poles, podiums and titles.',
      path: '/constructors',
    },
    { page, filter: nationality },
  )
}

export default async function ConstructorsPage({
  searchParams,
}: {
  searchParams: Promise<{ page?: string; nationality?: string }>
}) {
  const params = await searchParams
  const page = Number(params.page) || 1
  const pageSize = 50
  const nationality = params.nationality || undefined

  const [constructorsResponse, nationalitiesResult] = await Promise.allSettled([
    api.constructors.list(page, pageSize, nationality) as Promise<PaginatedResponse<Constructor>>,
    api.constructors.nationalities(),
  ])

  const { data: constructors, total } =
    constructorsResponse.status === 'fulfilled'
      ? constructorsResponse.value
      : { data: [] as Constructor[], total: 0 }

  const nationalities =
    nationalitiesResult.status === 'fulfilled' ? nationalitiesResult.value.nationalities : []

  return (
    <div className="space-y-6">
      <PageHero
        title="Constructors"
        description={`${total} constructors${nationality ? ` from ${nationality}` : ' across F1 history'}`}
      />

      <Suspense>
        <ListFilter label="Nationality" paramName="nationality" options={nationalities} />
      </Suspense>

      <FadeIn>
        <Table aria-label="Constructors">
          <TableHeader>
            <TableRow>
              <TableHead>Name</TableHead>
              <TableHead>Nationality</TableHead>
              <TableHead className="w-12 text-right">
                <span className="sr-only">Favourite</span>
              </TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {constructors.map((constructor) => (
              <TableRow key={constructor.id}>
                <TableCell>
                  <Link
                    href={`/constructors/${constructor.ref}`}
                    className="hover:text-primary inline-flex items-center gap-2.5 font-medium transition-colors"
                  >
                    {constructor.color && (
                      <span
                        className="inline-block h-4 w-1"
                        style={{ backgroundColor: constructor.color }}
                      />
                    )}
                    {constructor.name}
                  </Link>
                </TableCell>
                <TableCell className="text-muted-foreground">
                  <span className="inline-flex items-center gap-1.5">
                    {constructor.nationality && <CountryFlag code={constructor.countryCode} />}
                    {constructor.nationality ?? '—'}
                  </span>
                </TableCell>
                <TableCell className="text-right">
                  <FavouriteButton
                    type="constructor"
                    entityRef={constructor.ref}
                    name={constructor.name}
                    detail={constructor.nationality}
                    countryCode={constructor.countryCode}
                    color={constructor.color}
                  />
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </FadeIn>

      <Suspense>
        <Pagination total={total} page={page} pageSize={pageSize} />
      </Suspense>

      <NationalityLinks
        heading="F1 teams by nationality"
        links={CONSTRUCTOR_NATIONALITY_PAGES.map((n) => ({
          label: n.label,
          href: constructorNationalityHref(n),
        }))}
      />
    </div>
  )
}
