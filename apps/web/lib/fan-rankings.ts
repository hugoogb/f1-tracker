import { group, listOf } from '@/lib/page-summary'
import type { Driver } from '@/lib/types'

export type FanRankingSlug =
  | 'most-podiums-without-a-win'
  | 'most-starts-before-first-win'
  | 'longest-winning-streak'
  | 'longest-podium-streak'
  | 'longest-points-streak'
  | 'youngest-race-winners'
  | 'oldest-race-winners'
  | 'best-pole-to-win-conversion'

export interface FanRaceRef {
  year: number
  round: number
  name: string
  date: string | null
}

export interface FanRecordRow {
  rank: number
  driver: Driver
  value: number
  days?: number
  starts?: number
  poles?: number
  wins?: number
  missedRaces?: number
  active?: boolean
  race?: FanRaceRef
  firstRace?: FanRaceRef
  lastRace?: FanRaceRef
}

export interface FanRecordOmission {
  driver: Driver
  race: FanRaceRef
  value?: number
  days?: number
}

export interface FanRecordResponse {
  record: FanRankingSlug
  label: string
  format: 'integer' | 'percent' | 'age'
  minPoles: number | null
  notes: string[]
  data: FanRecordRow[]
  omitted: FanRecordOmission[]
  running: Omit<FanRecordRow, 'rank'>[]
  total: number
}

export interface FanRanking {
  slug: FanRankingSlug
  title: string
}

export const FAN_RANKINGS: readonly FanRanking[] = [
  { slug: 'most-podiums-without-a-win', title: 'Most F1 Podiums Without a Win' },
  { slug: 'most-starts-before-first-win', title: 'Most F1 Starts Before a First Win' },
  { slug: 'longest-winning-streak', title: 'Longest F1 Winning Streaks' },
  { slug: 'longest-podium-streak', title: 'Longest F1 Podium Streaks' },
  { slug: 'longest-points-streak', title: 'Longest F1 Points Streaks' },
  { slug: 'youngest-race-winners', title: 'Youngest F1 Race Winners' },
  { slug: 'oldest-race-winners', title: 'Oldest F1 Race Winners' },
  { slug: 'best-pole-to-win-conversion', title: 'Best F1 Pole-to-Win Conversion' },
]

export const fanRankingHref = (ranking: FanRanking) => `/records/drivers/${ranking.slug}`

export const findFanRanking = (entity: string, slug: string) =>
  entity === 'drivers' ? FAN_RANKINGS.find((r) => r.slug === slug) : undefined

export const fanDriverName = ({ driver }: { driver: Driver }) =>
  `${driver.firstName} ${driver.lastName}`

export const fanRaceName = (race: FanRaceRef) => `${race.year} ${race.name}`

export const fanRaceHref = (race: FanRaceRef) => `/seasons/${race.year}/races/${race.round}`

const count = (n: number, one: string, many = `${one}s`) => `${group(n)} ${n === 1 ? one : many}`

export const formatAge = (years: number, days = 0) =>
  `${count(years, 'year')}, ${count(days, 'day')}`

export function formatFanValue(
  row: Pick<FanRecordRow, 'value' | 'days'>,
  format: FanRecordResponse['format'],
): string {
  if (format === 'percent') return `${(row.value * 100).toFixed(1)}%`
  if (format === 'age') return formatAge(row.value, row.days)
  return group(row.value)
}

const STREAK_UNITS: Partial<Record<FanRankingSlug, string>> = {
  'longest-winning-streak': 'wins',
  'longest-podium-streak': 'podiums',
  'longest-points-streak': 'points finishes',
}

function leaderSentence(res: FanRecordResponse, leaders: readonly FanRecordRow[]): string {
  const [first] = leaders
  const names = listOf(leaders.map(fanDriverName))
  const alone = leaders.length === 1
  const value = formatFanValue(first, res.format)
  const at = (race: FanRaceRef | undefined) => (alone && race ? ` at the ${fanRaceName(race)}` : '')

  switch (res.record) {
    case 'most-podiums-without-a-win':
      return `${names} ${alone ? 'has' : 'share'} the most Formula 1 podiums without a win: ${value}${
        alone && first.starts ? ` from ${count(first.starts, 'start')}` : ''
      }.`
    case 'most-starts-before-first-win':
      return `${names} waited longest for a first Formula 1 win: ${count(first.value, 'start')} before winning${at(first.race)}.`
    case 'youngest-race-winners':
      return `${names} ${alone ? 'is the youngest winner' : 'are the youngest winners'} of a Formula 1 Grand Prix: ${value}${at(first.race)}.`
    case 'oldest-race-winners':
      return `${names} ${alone ? 'is the oldest winner' : 'are the oldest winners'} in the recorded Formula 1 results: ${value}${at(first.race)}.`
    case 'best-pole-to-win-conversion':
      return `${names} ${alone ? 'has' : 'share'} the best pole-to-win rate in Formula 1 among drivers with at least ${res.minPoles} poles: ${value}${
        alone ? `, ${count(first.wins ?? 0, 'win')} from ${count(first.poles ?? 0, 'pole')}` : ''
      }.`
    default:
      return `${names} ${alone ? 'holds' : 'share'} the Formula 1 record for consecutive ${STREAK_UNITS[res.record]}: ${value}${
        alone && first.firstRace && first.lastRace
          ? `, from the ${fanRaceName(first.firstRace)} to the ${fanRaceName(first.lastRace)}${
              first.missedRaces ? `, not counting ${count(first.missedRaces, 'race')} missed` : ''
            }`
          : ''
      }.`
  }
}

export function fanRankingSummary(res: FanRecordResponse): string {
  const leaders = res.data.filter((row) => row.rank === 1)
  if (leaders.length === 0) return ''
  const parts = [leaderSentence(res, leaders)]

  const [leader] = leaders
  if (res.record === 'oldest-race-winners') {
    const older = res.omitted.filter(
      (o) =>
        (o.value ?? 0) > leader.value ||
        (o.value === leader.value && (o.days ?? 0) > (leader.days ?? 0)),
    )
    for (const o of older) {
      parts.push(
        `${fanDriverName(o)} was older, at ${formatAge(o.value ?? 0, o.days)}, when sharing a car at the ${fanRaceName(o.race)}, but the data has no winner for that race.`,
      )
    }
  }

  const chasers = res.data.filter((row) => row.rank !== 1).slice(0, 2)
  if (chasers.length > 0) {
    parts.push(
      `Next: ${listOf(chasers.map((row) => `${fanDriverName(row)} (${formatFanValue(row, res.format)})`))}.`,
    )
  }
  const [longest] = res.running
  if (longest) {
    parts.push(
      `Longest still running: ${group(longest.value)}, by ${listOf(res.running.map(fanDriverName))}.`,
    )
  }
  return parts.join(' ')
}

export function omissionNote(omission: FanRecordOmission): string {
  const age =
    omission.value === undefined ? '' : `, aged ${formatAge(omission.value, omission.days)}`
  return `Not ranked: ${fanDriverName(omission)}, who shared a car at the ${fanRaceName(omission.race)}${age}. The data has no winner for that race, so it cannot confirm a win or rule one out.`
}
