import { describe, expect, it } from 'vitest'
import type { ReactElement } from 'react'
import { raceEventBands } from './race-event-bands'
import type { ChartBands } from '@/lib/race-conditions'

describe('raceEventBands', () => {
  it('returns nothing without bands', () => {
    expect(raceEventBands(null)).toEqual([])
  })

  it('pads each lap range by half a lap, rain first', () => {
    const bands: ChartBands = {
      periods: [
        { kind: 'vsc', startLap: 28, endLap: 28 },
        { kind: 'sc', startLap: 30, endLap: 31 },
      ],
      rainLaps: [10, 11, 12, 20],
    }
    const els = raceEventBands(bands) as ReactElement<{ x1: number; x2: number }>[]
    expect(els.map((e) => [e.props.x1, e.props.x2])).toEqual([
      [9.5, 12.5],
      [19.5, 20.5],
      [27.5, 28.5],
      [29.5, 31.5],
    ])
  })
})
