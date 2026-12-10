import { notFound } from 'next/navigation'
import { api } from '@/lib/api'
import {
  ConstructorComparison,
  constructorCompareSummary,
  type ConstructorCompareResponse,
} from '@/components/compare/constructor-comparison'
import { findPair, pairHref, type CuratedPair } from '@/lib/curated-comparisons'
import { constructorPairCard } from '@/lib/pair-card'
import { SITE_DESCRIPTION, buildMetadata } from '@/lib/seo'

export function generateStaticParams() {
  return []
}

const load = ({ a, b }: CuratedPair) =>
  api.compare.curatedConstructors(a, b) as Promise<ConstructorCompareResponse>

export async function generateMetadata({ params }: { params: Promise<{ pair: string }> }) {
  const { pair: slug } = await params
  const pair = findPair('constructors', slug)
  const path = pair ? pairHref('constructors', pair) : `/compare/constructors/${slug}`
  try {
    if (!pair) throw new Error('not a curated pair')
    const data = await load(pair)
    return buildMetadata({
      title: `${pair.label}: F1 Head-to-Head Record`,
      description: constructorCompareSummary(data),
      path,
      image: `${path}/opengraph-image`,
      imageAlt: constructorPairCard(data).alt,
    })
  } catch {
    return buildMetadata({
      title: 'Compare Constructors',
      description: SITE_DESCRIPTION,
      path,
      noindex: true,
    })
  }
}

export default async function CuratedConstructorComparisonPage({
  params,
}: {
  params: Promise<{ pair: string }>
}) {
  const { pair: slug } = await params
  const pair = findPair('constructors', slug)
  if (!pair) notFound()
  return <ConstructorComparison data={await load(pair)} />
}
