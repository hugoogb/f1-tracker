import { ImageResponse } from 'next/og'
import type { DriverCompareResponse } from '@/components/compare/driver-comparison'
import { OgCard, OgFallbackCard } from '@/components/seo/og-card'
import { api } from '@/lib/api'
import { findPair } from '@/lib/curated-comparisons'
import { driverPairCard, type PairCard } from '@/lib/pair-card'
import { SITE_NAME } from '@/lib/seo'

export const alt = `Driver head-to-head card — ${SITE_NAME}`
export const size = { width: 1200, height: 630 }
export const contentType = 'image/png'

export function generateStaticParams() {
  return []
}

export default async function Image({ params }: { params: Promise<{ pair: string }> }) {
  const { pair: slug } = await params
  const pair = findPair('drivers', slug)

  let card: PairCard
  try {
    if (!pair) throw new Error('not a curated pair')
    card = driverPairCard(
      (await api.compare.curatedDrivers(pair.a, pair.b)) as DriverCompareResponse,
    )
  } catch {
    return new ImageResponse(
      <OgFallbackCard eyebrow="Head to head" title="Formula 1 driver comparisons" />,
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
