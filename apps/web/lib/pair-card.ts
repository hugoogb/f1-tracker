import type { ConstructorCompareResponse } from '@/components/compare/constructor-comparison'
import type { DriverCompareResponse } from '@/components/compare/driver-comparison'
import type { OgStat } from '@/components/seo/og-card'
import { group } from '@/lib/page-summary'

interface PairSide {
  name: string
  ahead: number
  wins: number
}

export interface PairCard {
  title: string
  subtitle: string
  stats: OgStat[]
  alt: string
}

function pairCard(one: PairSide, two: PairSide, races: number, measure: string): PairCard {
  const met = races > 0
  const title = `${one.name} vs ${two.name}`
  const subtitle = met
    ? `${measure} in ${group(races)} races together`
    : 'Never raced each other. Career wins:'
  const stats = [one, two].map((side) => ({
    label: side.name,
    value: group(met ? side.ahead : side.wins),
  }))
  const score = stats.map(({ label, value }) => `${label} ${value}`).join(', ')
  return { title, subtitle, stats, alt: `${title}. ${subtitle.replace(/:$/, '')}: ${score}` }
}

export function driverPairCard({
  driver1,
  driver2,
  headToHead,
}: Pick<DriverCompareResponse, 'driver1' | 'driver2' | 'headToHead'>): PairCard {
  return pairCard(
    { name: driver1.lastName, ahead: headToHead.driver1Wins, wins: driver1.stats.wins },
    { name: driver2.lastName, ahead: headToHead.driver2Wins, wins: driver2.stats.wins },
    headToHead.totalRaces,
    'Times finished ahead',
  )
}

export function constructorPairCard({
  constructor1,
  constructor2,
  headToHead,
}: Pick<ConstructorCompareResponse, 'constructor1' | 'constructor2' | 'headToHead'>): PairCard {
  return pairCard(
    { name: constructor1.name, ahead: headToHead.constructor1Wins, wins: constructor1.stats.wins },
    { name: constructor2.name, ahead: headToHead.constructor2Wins, wins: constructor2.stats.wins },
    headToHead.totalRaces,
    'Better results',
  )
}
