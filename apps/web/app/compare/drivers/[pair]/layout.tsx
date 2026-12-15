import { notFound } from 'next/navigation'
import { findPair } from '@/lib/curated-comparisons'

export default async function CuratedDriverComparisonLayout({
  children,
  params,
}: {
  children: React.ReactNode
  params: Promise<{ pair: string }>
}) {
  const { pair } = await params
  if (!findPair('drivers', pair)) notFound()
  return children
}
