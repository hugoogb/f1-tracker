import { describe, expect, it } from 'vitest'
import { chartBands, conditionsLine, lapRanges } from './race-conditions'
import type { RaceConditions } from './types'

const base: RaceConditions = {
  raceId: 'r',
  available: true,
  periods: [],
  weather: null,
  wet: null,
  messages: [],
}

const weather = (rainLaps: number[]) => ({
  airMin: null,
  airMax: null,
  trackMin: null,
  trackMax: null,
  humidityAvg: null,
  windMax: null,
  rainLaps,
  byLap: [],
})

const saoPaulo: RaceConditions = {
  ...base,
  wet: true,
  periods: [
    { kind: 'sc', startLap: 10, endLap: 12 },
    { kind: 'vsc', startLap: 20, endLap: 21 },
    { kind: 'sc', startLap: 30, endLap: 33 },
    { kind: 'red', startLap: 40, endLap: 40 },
  ],
}

describe('conditionsLine', () => {
  it('summarises a wet race with every kind of period', () => {
    expect(conditionsLine(saoPaulo)).toBe('Wet · 2 SC · 1 VSC · Red flag')
  })

  it('pluralises red flags', () => {
    const c = {
      ...base,
      periods: [
        { kind: 'red' as const, startLap: 1, endLap: 1 },
        { kind: 'red' as const, startLap: 5, endLap: 5 },
      ],
    }
    expect(conditionsLine(c)).toBe('2 red flags')
  })

  it('is null when unavailable', () => {
    expect(conditionsLine({ ...saoPaulo, available: false })).toBeNull()
  })

  it('is null for a dry race with no periods', () => {
    expect(conditionsLine({ ...base, wet: false })).toBeNull()
  })
})

describe('chartBands', () => {
  it('is null when unavailable', () => {
    expect(chartBands({ ...saoPaulo, available: false })).toBeNull()
    expect(chartBands(null)).toBeNull()
  })

  it('is null when there are no periods and no rain', () => {
    expect(chartBands({ ...base, weather: weather([]) })).toBeNull()
  })

  it('carries periods and rain laps', () => {
    const c = { ...saoPaulo, weather: weather([3, 4]) }
    expect(chartBands(c)).toEqual({ periods: saoPaulo.periods, rainLaps: [3, 4] })
  })

  it('works with rain only', () => {
    expect(chartBands({ ...base, weather: weather([7]) })).toEqual({ periods: [], rainLaps: [7] })
  })
})

describe('lapRanges', () => {
  it('merges consecutive laps', () => {
    expect(lapRanges([12, 13, 14, 20])).toEqual([
      [12, 14],
      [20, 20],
    ])
  })

  it('is empty for no laps', () => {
    expect(lapRanges([])).toEqual([])
  })
})
