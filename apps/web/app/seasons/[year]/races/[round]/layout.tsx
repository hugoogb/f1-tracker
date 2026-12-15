import { notFound } from 'next/navigation'
import { api, notFoundIfMissing } from '@/lib/api'

export default async function RaceLayout({
  children,
  params,
}: {
  children: React.ReactNode
  params: Promise<{ year: string; round: string }>
}) {
  const { year: yearStr, round: roundStr } = await params
  const year = parseInt(yearStr, 10)
  const round = parseInt(roundStr, 10)
  if (isNaN(year) || isNaN(round)) notFound()
  await notFoundIfMissing(api.races.get(year, round))
  return children
}
