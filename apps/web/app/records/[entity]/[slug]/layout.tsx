import { notFound } from 'next/navigation'
import { findFanRanking } from '@/lib/fan-rankings'
import { findRanking } from '@/lib/seo-landing'

export default async function RankingLayout({
  children,
  params,
}: {
  children: React.ReactNode
  params: Promise<{ entity: string; slug: string }>
}) {
  const { entity, slug } = await params
  if (!findRanking(entity, slug) && !findFanRanking(entity, slug)) notFound()
  return children
}
