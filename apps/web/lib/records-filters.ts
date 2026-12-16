import type {
  RecordsExploreCategory,
  RecordsExploreEntity,
  RecordsExploreResponse,
} from '@/lib/types'

export interface RecordsFilters {
  entity: RecordsExploreEntity
  category: RecordsExploreCategory
  era: string
  from: string
  to: string
  nationality: string
  minStarts: string
  sort: 'asc' | 'desc'
}

export const EXPLORER_KEYS = [
  'entity',
  'category',
  'era',
  'from',
  'to',
  'nationality',
  'minStarts',
  'sort',
  'page',
] as const

export const RECORD_CATEGORIES: readonly {
  value: RecordsExploreCategory
  label: string
  constructorLabel?: string
}[] = [
  { value: 'wins', label: 'Wins' },
  { value: 'championships', label: 'Championships' },
  { value: 'podiums', label: 'Podiums' },
  { value: 'poles', label: 'Poles' },
  { value: 'fastest_laps', label: 'Fastest laps' },
  { value: 'starts', label: 'Starts', constructorLabel: 'Entries' },
  { value: 'points', label: 'Points scored' },
  { value: 'win_rate', label: 'Win rate' },
  { value: 'podium_rate', label: 'Podium rate' },
  { value: 'avg_finish', label: 'Average finish' },
  { value: 'avg_qualifying', label: 'Average qualifying' },
  { value: 'races_led', label: 'Races led since 2018' },
]

export const isRecordCategory = (value: string): value is RecordsExploreCategory =>
  RECORD_CATEGORIES.some((c) => c.value === value)

export const isAverage = (category: RecordsExploreCategory) =>
  category === 'avg_finish' || category === 'avg_qualifying'

export const defaultSort = (category: RecordsExploreCategory): 'asc' | 'desc' =>
  isAverage(category) ? 'asc' : 'desc'

export const DEFAULT_FILTERS: RecordsFilters = {
  entity: 'driver',
  category: 'wins',
  era: '',
  from: '',
  to: '',
  nationality: '',
  minStarts: '',
  sort: 'desc',
}

const YEAR = /^(19[5-9]|20\d)\d$/

export function applyFilters(
  current: RecordsFilters,
  patch: Partial<RecordsFilters>,
): RecordsFilters {
  const next = { ...current, ...patch }
  if (next.entity !== current.entity) next.nationality = ''
  if (next.category !== current.category) {
    next.sort = defaultSort(next.category)
    if (isAverage(next.category) !== isAverage(current.category)) next.minStarts = ''
  }
  if (patch.era) {
    next.from = ''
    next.to = ''
  }
  if (patch.from || patch.to) next.era = ''
  if (next.from && next.to && next.from > next.to) {
    if (patch.from) next.to = next.from
    else next.from = next.to
  }
  return next
}

export function parseFilters(params: URLSearchParams): { filters: RecordsFilters; page: number } {
  const text = (key: string) => params.get(key) ?? ''
  const matching = (key: string, pattern: RegExp) => (pattern.test(text(key)) ? text(key) : '')
  const rawCategory = text('category')
  const category = isRecordCategory(rawCategory) ? rawCategory : DEFAULT_FILTERS.category
  const sort = text('sort')
  const era = text('era')
  const from = era ? '' : matching('from', YEAR)
  const to = era ? '' : matching('to', YEAR)
  const page = Number.parseInt(text('page'), 10)
  return {
    filters: {
      entity: text('entity') === 'constructor' ? 'constructor' : 'driver',
      category,
      era,
      from,
      to: from && to && from > to ? from : to,
      nationality: text('nationality'),
      minStarts: matching('minStarts', /^\d+$/),
      sort: sort === 'asc' || sort === 'desc' ? sort : defaultSort(category),
    },
    page: page > 0 ? page : 1,
  }
}

export function serialiseFilters(filters: RecordsFilters, page: number): string {
  const params = new URLSearchParams()
  if (filters.entity !== DEFAULT_FILTERS.entity) params.set('entity', filters.entity)
  if (filters.category !== DEFAULT_FILTERS.category) params.set('category', filters.category)
  for (const key of ['era', 'from', 'to', 'nationality', 'minStarts'] as const) {
    if (filters[key]) params.set(key, filters[key])
  }
  if (filters.sort !== defaultSort(filters.category)) params.set('sort', filters.sort)
  if (page > 1) params.set('page', String(page))
  return params.toString()
}

export function rangeLabel(result: Pick<RecordsExploreResponse, 'yearFrom' | 'yearTo'>): string {
  const { yearFrom, yearTo } = result
  if (yearFrom === null && yearTo === null) return 'All time'
  if (yearTo === null) return `${yearFrom} onwards`
  if (yearFrom === null) return `Up to ${yearTo}`
  return yearFrom === yearTo ? String(yearFrom) : `${yearFrom}–${yearTo}`
}
