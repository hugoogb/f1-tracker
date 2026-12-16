import Link from 'next/link'
import { Breadcrumbs } from '@/components/layout/breadcrumbs'
import { PageHero } from '@/components/ui/page-hero'
import { PageSummary } from '@/components/ui/page-summary'
import { Panel, PanelContent, PanelHeader, PanelTitle } from '@/components/ui/panel'
import { PositionBadge } from '@/components/ui/position-badge'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { NationalityLinks } from '@/components/nationality/nationality-links'

interface NationalityLandingProps {
  label: string
  noun: 'driver' | 'team'
  parent: { label: string; href: string }
  summary: string
  startsLabel: string
  winners: { rank: number; name: string; href: string; wins: number; starts: number }[]
  members: { name: string; href: string }[]
  others: { label: string; href: string }[]
}

export function NationalityLanding({
  label,
  noun,
  parent,
  summary,
  startsLabel,
  winners,
  members,
  others,
}: NationalityLandingProps) {
  const winnersTitle = noun === 'driver' ? `${label} race winners` : `${label} race-winning teams`
  return (
    <div className="space-y-6">
      <Breadcrumbs items={[{ label: 'Home', href: '/' }, parent, { label: `${label} ${noun}s` }]} />
      <PageHero title={`${label} F1 ${noun}s`} />
      <PageSummary text={summary} />

      {winners.length > 0 && (
        <Panel>
          <PanelHeader>
            <PanelTitle>{winnersTitle}</PanelTitle>
          </PanelHeader>
          <PanelContent>
            <Table aria-label={winnersTitle}>
              <TableHeader>
                <TableRow>
                  <TableHead className="w-12">#</TableHead>
                  <TableHead>{noun === 'driver' ? 'Driver' : 'Team'}</TableHead>
                  <TableHead className="text-right">Wins</TableHead>
                  <TableHead className="text-right">{startsLabel}</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {winners.map((row) => (
                  <TableRow key={row.href}>
                    <TableCell>
                      <PositionBadge position={row.rank} size="sm" />
                    </TableCell>
                    <TableCell>
                      <Link
                        href={row.href}
                        prefetch={false}
                        className="hover:text-primary font-medium transition-colors"
                      >
                        {row.name}
                      </Link>
                    </TableCell>
                    <TableCell className="font-data text-right tabular-nums">{row.wins}</TableCell>
                    <TableCell className="font-data text-right tabular-nums">
                      {row.starts}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </PanelContent>
        </Panel>
      )}

      <Panel>
        <PanelHeader>
          <PanelTitle>
            Every {label} F1 {noun}
          </PanelTitle>
        </PanelHeader>
        <PanelContent>
          <ul className="grid gap-x-4 gap-y-1 text-sm sm:grid-cols-2 lg:grid-cols-3">
            {members.map((member) => (
              <li key={member.href}>
                <Link
                  href={member.href}
                  prefetch={false}
                  className="hover:text-primary transition-colors"
                >
                  {member.name}
                </Link>
              </li>
            ))}
          </ul>
        </PanelContent>
      </Panel>

      <NationalityLinks heading={`F1 ${noun}s by nationality`} links={others} />
    </div>
  )
}
