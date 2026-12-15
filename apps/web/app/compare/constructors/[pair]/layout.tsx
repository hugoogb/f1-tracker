import { notFound } from 'next/navigation'
import { findPair } from '@/lib/curated-comparisons'

export default async function CuratedConstructorComparisonLayout({
  children,
  params,
}: {
  children: React.ReactNode
  params: Promise<{ pair: string }>
}) {
  const { pair } = await params
  if (!findPair('constructors', pair)) notFound()
  return children
}
