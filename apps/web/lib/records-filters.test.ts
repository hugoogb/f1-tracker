import { describe, expect, it } from 'vitest'
import {
  DEFAULT_FILTERS,
  EXPLORER_KEYS,
  applyFilters,
  parseFilters,
  rangeLabel,
  serialiseFilters,
} from './records-filters'

const parse = (query: string) => parseFilters(new URLSearchParams(query))

describe('records explorer URL', () => {
  it('round-trips every filter through keys the Explore tab recognises', () => {
    const query =
      'entity=constructor&category=avg_finish&from=2015&to=2019&nationality=British&minStarts=30&sort=desc&page=2'
    const { filters, page } = parse(query)
    expect(serialiseFilters(filters, page)).toBe(query)
    const keys = [...new URLSearchParams(query).keys(), 'era']
    expect(keys.every((key) => (EXPLORER_KEYS as readonly string[]).includes(key))).toBe(true)
  })

  it('leaves the best-first order of each category out of the URL', () => {
    expect(parse('category=avg_finish').filters.sort).toBe('asc')
    expect(parse('category=wins').filters.sort).toBe('desc')
    expect(serialiseFilters(parse('category=avg_finish').filters, 1)).toBe('category=avg_finish')
  })

  it('never sends an era together with seasons, or a range the API refuses', () => {
    expect(parse('era=1961&from=1970').filters).toMatchObject({ era: '1961', from: '', to: '' })
    expect(parse('from=2019&to=2015').filters).toMatchObject({ from: '2019', to: '2019' })
    expect(parse('from=abc&to=1900').filters).toMatchObject({ from: '', to: '' })
  })
})

describe('changing a filter', () => {
  it('swaps between an era and a season range', () => {
    const ranged = applyFilters({ ...DEFAULT_FILTERS, era: '1961' }, { from: '1970' })
    expect(ranged).toMatchObject({ era: '', from: '1970' })
    expect(applyFilters(ranged, { era: '1961' })).toMatchObject({ era: '1961', from: '' })
  })

  it('drags the other end along when the range would be inverted', () => {
    const range = { ...DEFAULT_FILTERS, from: '2010', to: '2015' }
    expect(applyFilters(range, { from: '2020' })).toMatchObject({ from: '2020', to: '2020' })
    expect(applyFilters(range, { to: '2005' })).toMatchObject({ from: '2005', to: '2005' })
  })

  it('resets what no longer applies', () => {
    const current = { ...DEFAULT_FILTERS, nationality: 'Thai', minStarts: '50' }
    expect(applyFilters(current, { entity: 'constructor' }).nationality).toBe('')
    expect(applyFilters(current, { category: 'avg_finish' })).toMatchObject({
      sort: 'asc',
      minStarts: '',
    })
    expect(applyFilters(current, { category: 'poles' }).minStarts).toBe('50')
  })
})

describe('rangeLabel', () => {
  it.each([
    [null, null, 'All time'],
    [2024, 2024, '2024'],
    [2015, 2019, '2015–2019'],
    [2025, null, '2025 onwards'],
    [null, 1960, 'Up to 1960'],
  ])('%s to %s', (yearFrom, yearTo, label) => {
    expect(rangeLabel({ yearFrom, yearTo })).toBe(label)
  })
})
