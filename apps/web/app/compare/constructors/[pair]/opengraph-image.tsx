import { ImageResponse } from 'next/og'
import type { ConstructorCompareResponse } from '@/components/compare/constructor-comparison'
import { OgCard, OgFallbackCard } from '@/components/seo/og-card'
import { api } from '@/lib/api'
import { findPair } from '@/lib/curated-comparisons'
import { constructorPairCard, type PairCard } from '@/lib/pair-card'
import { SITE_NAME } from '@/lib/seo'

export const alt = `Constructor head-to-head card — ${SITE_NAME}`
export const size = { width: 1200, height: 630 }
export const contentType = 'image/png'

export function generateStaticParams() {
  return []
}

export default async function Image({ params }: { params: Promise<{ pair: string }> }) {
  const { pair: slug } = await params
  const pair = findPair('constructors', slug)

  let card: PairCard
  try {
    if (!pair) throw new Error('not a curated pair')
    card = constructorPairCard(
      (await api.compare.curatedConstructors(pair.a, pair.b)) as ConstructorCompareResponse,
    )
  } catch {
    return new ImageResponse(
      <OgFallbackCard eyebrow="Head to head" title="Formula 1 constructor comparisons" />,
      size,
    )
  }

  return new ImageResponse(
    <OgCard
      eyebrow="Head to head"
      title={card.title}
      subtitle={card.subtitle}
      stats={card.stats}
      largeStats
    />,
    size,
  )
}
