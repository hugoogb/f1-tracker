import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { describe, expect, it } from 'vitest'
import {
  FAN_RANKINGS,
  fanRankingHref,
  fanRankingSummary,
  findFanRanking,
  formatFanValue,
  type FanRecordResponse,
} from './fan-rankings'
import { RECORD_RANKINGS, rankingHref } from './seo-landing'

const driver = (lastName: string) =>
  ({ ref: lastName.toLowerCase(), firstName: 'A', lastName }) as never
const race = (year: number, name: string) => ({ year, round: 1, name, date: null })
const res = (over: Partial<FanRecordResponse>): FanRecordResponse => ({
  record: 'longest-winning-streak',
  label: '',
  format: 'integer',
  minPoles: null,
  notes: [],
  data: [],
  running: [],
  total: 0,
  ...over,
})

describe('fan ranking routes', () => {
  it('share no URL with the explorer rankings or each other', () => {
    const urls = [...FAN_RANKINGS.map(fanRankingHref), ...RECORD_RANKINGS.map(rankingHref)]
    expect(new Set(urls).size).toBe(urls.length)
  })

  it('exist for drivers only, and unknown slugs resolve to nothing', () => {
    expect(findFanRanking('drivers', 'youngest-race-winners')?.title).toContain('Youngest')
    expect(findFanRanking('teams', 'youngest-race-winners')).toBeUndefined()
    expect(findFanRanking('drivers', 'most-crashes')).toBeUndefined()
  })

  it('match the records the API serves', () => {
    const router = readFileSync(
      fileURLToPath(new URL('../../../pipeline/src/api/routers/fan_records.py', import.meta.url)),
      'utf8',
    )
    const served = /FanRecord = Literal\[([^\]]+)\]/.exec(router)![1].match(/[a-z-]{5,}/g)!
    expect([...served].sort()).toEqual(FAN_RANKINGS.map((r) => r.slug).sort())
  })
})

describe('formatFanValue', () => {
  it('formats each kind', () => {
    expect(formatFanValue({ value: 189 }, 'integer')).toBe('189')
    expect(formatFanValue({ value: 0.76923 }, 'percent')).toBe('76.9%')
    expect(formatFanValue({ value: 18, days: 1 }, 'age')).toBe('18 years, 1 day')
    expect(formatFanValue({ value: 20, days: 0 }, 'age')).toBe('20 years, 0 days')
  })
})

describe('fanRankingSummary', () => {
  it('says nothing without rows', () => {
    expect(fanRankingSummary(res({}))).toBe('')
  })

  it('names a streak, its span and the longest still running', () => {
    const text = fanRankingSummary(
      res({
        data: [
          {
            rank: 1,
            driver: driver('V'),
            value: 10,
            firstRace: race(2023, 'Miami Grand Prix'),
            lastRace: race(2023, 'Italian Grand Prix'),
          },
          { rank: 2, driver: driver('K'), value: 5 },
        ],
        running: [{ driver: driver('N'), value: 2 }],
      }),
    )
    expect(text).toBe(
      'A V holds the Formula 1 record for consecutive wins: 10, from the 2023 Miami Grand Prix to the 2023 Italian Grand Prix. Next: A K (5). Longest still running: 2, by A N.',
    )
  })

  it('says when a streak carries over a missed race', () => {
    const text = fanRankingSummary(
      res({
        record: 'longest-points-streak',
        data: [
          {
            rank: 1,
            driver: driver('H'),
            value: 54,
            missedRaces: 1,
            firstRace: race(2018, 'British Grand Prix'),
            lastRace: race(2021, 'Monaco Grand Prix'),
          },
        ],
      }),
    )
    expect(text).toContain('to the 2021 Monaco Grand Prix, not counting 1 race missed.')
  })

  it('reports a shared lead without attributing one driver’s details to both', () => {
    const text = fanRankingSummary(
      res({
        record: 'most-podiums-without-a-win',
        data: [
          { rank: 1, driver: driver('H'), value: 13, starts: 183 },
          { rank: 1, driver: driver('J'), value: 13, starts: 80 },
        ],
      }),
    )
    expect(text).toBe('A H and A J share the most Formula 1 podiums without a win: 13.')
  })

  it('states the pole minimum with the rate', () => {
    const text = fanRankingSummary(
      res({
        record: 'best-pole-to-win-conversion',
        format: 'percent',
        minPoles: 10,
        data: [{ rank: 1, driver: driver('V'), value: 0.76923, wins: 40, poles: 52 }],
      }),
    )
    expect(text).toBe(
      'A V has the best pole-to-win rate in Formula 1 among drivers with at least 10 poles: 76.9%, 40 wins from 52 poles.',
    )
  })
})
