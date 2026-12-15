import { notFound } from 'next/navigation'
import { api, notFoundIfMissing } from '@/lib/api'

export default async function SeasonLayout({
  children,
  params,
}: {
  children: React.ReactNode
  params: Promise<{ year: string }>
}) {
  const year = parseInt((await params).year, 10)
  if (isNaN(year)) notFound()
  await notFoundIfMissing(api.seasons.get(year))
  return children
}
