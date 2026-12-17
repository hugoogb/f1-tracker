import type { ConditionsPeriod, RaceConditions } from './types'

export interface ChartBands {
  periods: ConditionsPeriod[]
  rainLaps: number[]
}

export function conditionsLine(c: RaceConditions): string | null {
  if (!c.available) return null
  const count = (kind: ConditionsPeriod['kind']) => c.periods.filter((p) => p.kind === kind).length
  const sc = count('sc')
  const vsc = count('vsc')
  const red = count('red')
  const parts = [
    c.wet === true ? 'Wet' : null,
    sc > 0 ? `${sc} SC` : null,
    vsc > 0 ? `${vsc} VSC` : null,
    red === 1 ? 'Red flag' : red > 1 ? `${red} red flags` : null,
  ].filter((part): part is string => part !== null)
  return parts.length > 0 ? parts.join(' · ') : null
}

export function chartBands(c: RaceConditions | null): ChartBands | null {
  if (!c || !c.available) return null
  const rainLaps = c.weather?.rainLaps ?? []
  if (c.periods.length === 0 && rainLaps.length === 0) return null
  return { periods: c.periods, rainLaps }
}

export function lapRanges(laps: number[]): [number, number][] {
  const ranges: [number, number][] = []
  for (const lap of [...laps].sort((a, b) => a - b)) {
    const last = ranges[ranges.length - 1]
    if (last && lap <= last[1] + 1) last[1] = Math.max(last[1], lap)
    else ranges.push([lap, lap])
  }
  return ranges
}
