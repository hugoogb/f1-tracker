import Link from 'next/link'

import { cn } from '@/lib/utils'

export function SectionHeader({
  title,
  href,
  linkLabel = 'View all',
  as: Heading = 'h2',
  id,
  className,
}: {
  title: string
  href?: string
  linkLabel?: string
  as?: 'h2' | 'h3'
  id?: string
  className?: string
}) {
  return (
    <div className={cn('flex items-end justify-between gap-4', className)}>
      <Heading id={id}>{title}</Heading>
      {href && (
        <Link
          href={href}
          className="font-data text-primary hover:text-foreground focus-ring shrink-0 text-xs font-semibold tracking-wider uppercase transition-colors"
        >
          {linkLabel}
        </Link>
      )}
    </div>
  )
}
