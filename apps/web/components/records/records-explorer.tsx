'use client'

import { useCallback, useEffect, useMemo, useState } from 'react'
import Link from 'next/link'
import { useSearchParams } from 'next/navigation'
import { AlertTriangle, ArrowDownWideNarrow, ArrowUpNarrowWide, SearchX } from 'lucide-react'

import { ApiError, fetchRecordsExplore } from '@/lib/api'
import type {
  RecordsExploreCategory,
  RecordsExploreEntity,
  RecordsExploreResponse,
} from '@/lib/types'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Panel, PanelContent, PanelHeader, PanelTitle } from '@/components/ui/panel'
import { DriverAvatar } from '@/components/ui/driver-avatar'
import { EmptyState } from '@/components/ui/empty-state'
import { Input } from '@/components/ui/input'
import { PositionBadge } from '@/components/ui/position-badge'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { formatPoints } from '@/lib/utils'
import {
  RECORD_CATEGORIES,
  applyFilters,
  defaultSort,
  isAverage,
  isRecordCategory,
  parseFilters,
  rangeLabel,
  serialiseFilters,
  type RecordsFilters,
} from '@/lib/records-filters'

export interface ExplorerEra {
  id: string
  label: string
  era: string
}

interface RecordsExplorerProps {
  eras: ExplorerEra[]
  years: number[]
  driverNationalities: string[]
  constructorNationalities: string[]
}

const PAGE_SIZE = 25
const ALL = 'all'

function categoryLabel(category: RecordsExploreCategory, entity: RecordsExploreEntity): string {
  const match = RECORD_CATEGORIES.find((c) => c.value === category)
  if (!match) return category
  return entity === 'constructor' && match.constructorLabel ? match.constructorLabel : match.label
}

function formatValue(value: number, format: RecordsExploreResponse['format']): string {
  if (format === 'percent') return `${(value * 100).toFixed(1)}%`
  if (format === 'average') return value.toFixed(2)
  if (format === 'decimal') return formatPoints(value)
  return String(value)
}

function FilterField({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-1.5">
      <span className="text-muted-foreground text-xs font-medium tracking-wider uppercase">
        {label}
      </span>
      {children}
    </div>
  )
}

export function RecordsExplorer({
  eras,
  years,
  driverNationalities,
  constructorNationalities,
}: RecordsExplorerProps) {
  const searchParams = useSearchParams()
  const [restored] = useState(() => parseFilters(new URLSearchParams(searchParams.toString())))
  const [filters, setFilters] = useState<RecordsFilters>(restored.filters)
  const [page, setPage] = useState(restored.page)
  const [attempt, setAttempt] = useState(0)
  const [result, setResult] = useState<RecordsExploreResponse | null>(null)
  const [settled, setSettled] = useState<{ key: string; error: string | null } | null>(null)

  const requestKey = useMemo(
    () => JSON.stringify([filters, page, attempt]),
    [filters, page, attempt],
  )
  const loading = settled?.key !== requestKey
  const error = settled?.key === requestKey ? settled.error : null

  useEffect(() => {
    const query = serialiseFilters(filters, page)
    const url = query ? `${window.location.pathname}?${query}` : window.location.pathname
    window.history.replaceState(null, '', url)
  }, [filters, page])

  useEffect(() => {
    const controller = new AbortController()
    fetchRecordsExplore(
      {
        entity: filters.entity,
        category: filters.category,
        era: filters.era || undefined,
        yearFrom: filters.from ? Number(filters.from) : undefined,
        yearTo: filters.to ? Number(filters.to) : undefined,
        nationality: filters.nationality || undefined,
        minStarts: filters.minStarts ? Number(filters.minStarts) : undefined,
        sort: filters.sort,
        page,
        limit: PAGE_SIZE,
      },
      controller.signal,
    )
      .then((data) => {
        setResult(data)
        setSettled({ key: requestKey, error: null })
      })
      .catch((reason: unknown) => {
        if (controller.signal.aborted) return
        setSettled({
          key: requestKey,
          error:
            reason instanceof ApiError && reason.status >= 400 && reason.status < 500
              ? 'Those filters are not a combination the records API accepts.'
              : 'The records API could not be reached. Nothing is wrong with your filters.',
        })
      })
    return () => controller.abort()
  }, [filters, page, requestKey])

  const update = useCallback((patch: Partial<RecordsFilters>) => {
    setPage(1)
    setFilters((current) => applyFilters(current, patch))
  }, [])

  const nationalities = filters.entity === 'driver' ? driverNationalities : constructorNationalities
  const totalPages = result ? Math.max(1, Math.ceil(result.total / result.pageSize)) : 1
  const isConstructor = filters.entity === 'constructor'
  const startsHeading = isConstructor ? 'Entries' : 'Starts'
  const floorNoun = (category: RecordsExploreCategory) =>
    isAverage(category) ? 'results' : startsHeading.toLowerCase()
  const bestFirst = filters.sort === defaultSort(filters.category)
  const sortLabel = isAverage(filters.category)
    ? bestFirst
      ? 'Best first'
      : 'Worst first'
    : bestFirst
      ? 'Highest first'
      : 'Lowest first'
  const noLapData = result?.coverage?.racesCovered === 0

  return (
    <Panel>
      <PanelHeader>
        <PanelTitle className="text-base">Filter records</PanelTitle>
      </PanelHeader>
      <PanelContent className="space-y-5">
        <div className="flex flex-wrap items-end gap-3">
          <FilterField label="Records for">
            <div className="flex gap-1" role="group" aria-label="Records for">
              {(['driver', 'constructor'] as const).map((value) => (
                <Button
                  key={value}
                  size="sm"
                  variant={filters.entity === value ? 'default' : 'outline'}
                  aria-pressed={filters.entity === value}
                  onClick={() => update({ entity: value })}
                >
                  {value === 'driver' ? 'Drivers' : 'Constructors'}
                </Button>
              ))}
            </div>
          </FilterField>

          <FilterField label="Category">
            <Select
              value={filters.category}
              onValueChange={(value: string | null) => {
                if (value && isRecordCategory(value)) update({ category: value })
              }}
            >
              <SelectTrigger className="w-[200px]" aria-label="Category">
                <SelectValue>
                  {(value: string | null) =>
                    value && isRecordCategory(value) ? categoryLabel(value, filters.entity) : 'Wins'
                  }
                </SelectValue>
              </SelectTrigger>
              <SelectContent>
                {RECORD_CATEGORIES.map((option) => (
                  <SelectItem key={option.value} value={option.value}>
                    {categoryLabel(option.value, filters.entity)}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </FilterField>

          {eras.length > 0 && (
            <FilterField label="Era">
              <Select
                value={filters.era || ALL}
                onValueChange={(value: string | null) =>
                  update({ era: !value || value === ALL ? '' : value })
                }
              >
                <SelectTrigger className="w-[200px]" aria-label="Era">
                  <SelectValue>
                    {(value: string | null) => {
                      const match = eras.find((era) => era.id === value)
                      return match ? `${match.era} · ${match.label}` : 'All time'
                    }}
                  </SelectValue>
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value={ALL}>All time</SelectItem>
                  {eras.map((era) => (
                    <SelectItem key={era.id} value={era.id}>
                      {era.era} · {era.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </FilterField>
          )}

          {years.length > 0 &&
            (['from', 'to'] as const).map((bound) => (
              <FilterField key={bound} label={`${bound} season`}>
                <Select
                  value={filters[bound] || ALL}
                  onValueChange={(value: string | null) =>
                    update({ [bound]: !value || value === ALL ? '' : value })
                  }
                >
                  <SelectTrigger className="w-[110px]" aria-label={`${bound} season`}>
                    <SelectValue>
                      {(value: string | null) => (value && value !== ALL ? value : 'Any')}
                    </SelectValue>
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value={ALL}>Any</SelectItem>
                    {years.map((year) => (
                      <SelectItem key={year} value={String(year)}>
                        {year}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </FilterField>
            ))}

          {nationalities.length > 0 && (
            <FilterField label="Nationality">
              <Select
                value={filters.nationality || ALL}
                onValueChange={(value: string | null) =>
                  update({ nationality: !value || value === ALL ? '' : value })
                }
              >
                <SelectTrigger className="w-[180px]" aria-label="Nationality">
                  <SelectValue>
                    {(value: string | null) => (value && value !== ALL ? value : 'All')}
                  </SelectValue>
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value={ALL}>All</SelectItem>
                  {nationalities.map((option) => (
                    <SelectItem key={option} value={option}>
                      {option}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </FilterField>
          )}

          <FilterField label={`Min ${floorNoun(filters.category)}`}>
            <Input
              type="number"
              min={0}
              inputMode="numeric"
              className="w-28"
              aria-label={`Minimum ${floorNoun(filters.category)}`}
              placeholder="Any"
              value={filters.minStarts}
              onChange={(event) => update({ minStarts: event.target.value.replace(/[^0-9]/g, '') })}
            />
          </FilterField>

          <Button
            size="sm"
            variant="outline"
            onClick={() => update({ sort: filters.sort === 'desc' ? 'asc' : 'desc' })}
          >
            {filters.sort === 'desc' ? (
              <ArrowDownWideNarrow className="size-4" aria-hidden />
            ) : (
              <ArrowUpNarrowWide className="size-4" aria-hidden />
            )}
            {sortLabel}
          </Button>
        </div>

        {result && (
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="outline">{categoryLabel(result.category, result.entity)}</Badge>
            <Badge variant="outline">{rangeLabel(result)}</Badge>
            {result.nationality && <Badge variant="outline">{result.nationality}</Badge>}
            {result.minStarts > 0 && (
              <Badge variant="outline">
                {result.minStarts}+ {floorNoun(result.category)}
              </Badge>
            )}
          </div>
        )}

        {result && <p className="text-muted-foreground text-xs leading-relaxed">{result.note}</p>}

        <div aria-busy={loading} aria-live="polite">
          {error ? (
            <div className="flex flex-col items-center justify-center py-12 text-center">
              <AlertTriangle className="text-label mb-3 size-10" strokeWidth={1} />
              <h3 className="text-base font-semibold">Could not load these records</h3>
              <p className="text-muted-foreground mt-1 max-w-sm text-sm">{error}</p>
              <Button
                size="sm"
                variant="outline"
                className="mt-4"
                onClick={() => setAttempt((n) => n + 1)}
              >
                Try again
              </Button>
            </div>
          ) : loading && !result ? (
            <div className="space-y-2" role="status" aria-label="Loading records">
              {Array.from({ length: 8 }).map((_, index) => (
                <Skeleton key={index} className="h-10 w-full" />
              ))}
            </div>
          ) : result && result.data.length === 0 ? (
            <EmptyState
              icon={SearchX}
              title={noLapData ? 'No lap data for these seasons' : 'Nothing matches those filters'}
              description={
                noLapData
                  ? `Races led can only be counted from ${result.coverage?.firstSeason}, where lap-by-lap data starts.`
                  : `No ${result.entity === 'driver' ? 'driver' : 'constructor'} clears every filter at once. Try more seasons or a lower minimum.`
              }
            />
          ) : result ? (
            <div className={loading ? 'opacity-50 transition-opacity' : 'transition-opacity'}>
              <Table aria-label={`${categoryLabel(result.category, result.entity)} records`}>
                <TableHeader>
                  <TableRow>
                    <TableHead className="w-12">#</TableHead>
                    <TableHead>{result.entity === 'driver' ? 'Driver' : 'Constructor'}</TableHead>
                    <TableHead className="text-right">{result.label}</TableHead>
                    {result.sampleLabel && (
                      <TableHead className="text-right whitespace-normal">
                        {result.sampleLabel}
                      </TableHead>
                    )}
                    <TableHead className="hidden text-right sm:table-cell">
                      {startsHeading}
                    </TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {result.data.map((row) => {
                    const driver = row.driver
                    const constructor = row.constructor
                    const key = driver?.ref ?? constructor?.ref ?? String(row.rank)
                    return (
                      <TableRow key={key}>
                        <TableCell>
                          <PositionBadge position={row.rank} size="sm" />
                        </TableCell>
                        <TableCell>
                          {driver ? (
                            <Link
                              href={`/drivers/${driver.ref}`}
                              className="inline-flex items-center gap-2"
                            >
                              <DriverAvatar
                                firstName={driver.firstName}
                                lastName={driver.lastName}
                              />
                              <span className="hover:text-primary font-medium transition-colors">
                                {driver.firstName} {driver.lastName}
                              </span>
                            </Link>
                          ) : constructor ? (
                            <Link
                              href={`/constructors/${constructor.ref}`}
                              className="inline-flex items-center gap-2"
                            >
                              {constructor.color && (
                                <span
                                  className="inline-block size-3"
                                  style={{ backgroundColor: constructor.color }}
                                />
                              )}
                              <span className="hover:text-primary font-medium transition-colors">
                                {constructor.name}
                              </span>
                            </Link>
                          ) : null}
                        </TableCell>
                        <TableCell className="font-data text-right tabular-nums">
                          {formatValue(row.value, result.format)}
                        </TableCell>
                        {result.sampleLabel && (
                          <TableCell className="text-muted-foreground font-data text-right tabular-nums">
                            {row.sample}
                          </TableCell>
                        )}
                        <TableCell className="text-muted-foreground font-data hidden text-right tabular-nums sm:table-cell">
                          {row.starts}
                        </TableCell>
                      </TableRow>
                    )
                  })}
                </TableBody>
              </Table>

              {totalPages > 1 && (
                <div className="flex flex-col items-center gap-3 pt-4 sm:flex-row sm:justify-between">
                  <p className="text-muted-foreground text-sm">
                    {(result.page - 1) * result.pageSize + 1}–
                    {Math.min(result.page * result.pageSize, result.total)} of {result.total}
                  </p>
                  <div className="flex items-center gap-2">
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={result.page <= 1 || loading}
                      onClick={() => setPage((current) => Math.max(1, current - 1))}
                    >
                      Previous
                    </Button>
                    <span className="text-muted-foreground px-1 text-sm">
                      {result.page} / {totalPages}
                    </span>
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={result.page >= totalPages || loading}
                      onClick={() => setPage((current) => current + 1)}
                    >
                      Next
                    </Button>
                  </div>
                </div>
              )}
            </div>
          ) : null}
        </div>
      </PanelContent>
    </Panel>
  )
}
