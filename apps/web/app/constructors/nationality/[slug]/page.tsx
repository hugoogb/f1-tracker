import { notFound } from 'next/navigation'
import { NationalityLanding } from '@/components/nationality/nationality-landing'
import { api } from '@/lib/api'
import { nationalitySummary } from '@/lib/page-summary'
import { MAX_API_PAGE_SIZE, collectAllPages } from '@/lib/paged-fetch'
import { SITE_DESCRIPTION, buildMetadata } from '@/lib/seo'
import {
  CONSTRUCTOR_NATIONALITY_PAGES,
  findConstructorNationalityBySlug,
  constructorNationalityHref,
  type NationalityPage,
} from '@/lib/seo-landing'
import type { Constructor } from '@/lib/types'

export function generateStaticParams() {
  return []
}

const WINNERS_LIMIT = 50

async function load(page: NationalityPage) {
  const ranked = { entity: 'constructor', nationality: page.nationality } as const
  const [members, winners, starters] = await Promise.all([
    collectAllPages<Constructor>((n) =>
      api.constructors.list(n, MAX_API_PAGE_SIZE, page.nationality),
    ),
    api.records.ranking({ ...ranked, category: 'wins', limit: WINNERS_LIMIT }),
    api.records.ranking({ ...ranked, category: 'starts', limit: 1 }),
  ])
  const rows = winners.data.flatMap(({ rank, value, starts, constructor }) =>
    constructor
      ? [
          {
            rank,
            name: constructor.name,
            href: `/constructors/${constructor.ref}`,
            wins: value,
            starts,
          },
        ]
      : [],
  )
  const summary = nationalitySummary({
    label: page.label,
    noun: 'team',
    total: members.length,
    started: starters.total,
    winners: { total: winners.total, top: rows[0] ?? null },
  })
  return { members, rows, summary }
}

interface Props {
  params: Promise<{ slug: string }>
}

export async function generateMetadata({ params }: Props) {
  const { slug } = await params
  const page = findConstructorNationalityBySlug(slug)
  const path = `/constructors/nationality/${slug}`
  try {
    if (!page) throw new Error('not a listed nationality')
    const { rows, summary } = await load(page)
    return buildMetadata({
      title: `${page.label} F1 Teams: Full List${rows.length > 0 ? ' & Race Winners' : ''}`,
      description: summary,
      path,
    })
  } catch {
    return buildMetadata({
      title: 'Constructors',
      description: SITE_DESCRIPTION,
      path,
      noindex: true,
    })
  }
}

export default async function ConstructorNationalityPage({ params }: Props) {
  const { slug } = await params
  const page = findConstructorNationalityBySlug(slug)
  if (!page) notFound()

  const { members, rows, summary } = await load(page)

  return (
    <NationalityLanding
      label={page.label}
      noun="team"
      parent={{ label: 'Constructors', href: '/constructors' }}
      summary={summary}
      startsLabel="Car entries"
      winners={rows}
      members={members.map((constructor) => ({
        name: constructor.name,
        href: `/constructors/${constructor.ref}`,
      }))}
      others={CONSTRUCTOR_NATIONALITY_PAGES.filter((n) => n.slug !== page.slug).map((n) => ({
        label: n.label,
        href: constructorNationalityHref(n),
      }))}
    />
  )
}
