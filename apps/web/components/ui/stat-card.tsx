import Link from 'next/link'

import { cn } from '@/lib/utils'
import { Panel } from '@/components/ui/panel'
import { AnimatedNumber } from '@/components/ui/motion'

interface StatCardProps {
  label: string
  value: number | string
  href?: string
  color?: string
  description?: string
  featured?: boolean
  className?: string
}

export function StatCard({
  label,
  value,
  href,
  color,
  description,
  featured = false,
  className,
}: StatCardProps) {
  const valueClass = cn('display tabular-nums', featured ? 'text-6xl' : 'text-4xl')
  const card = (
    <Panel
      size="sm"
      accent={color}
      className={cn('gap-1 px-4 py-4', href && 'hover:bg-surface-2 transition-colors', className)}
    >
      <p className="label">{label}</p>
      {typeof value === 'number' ? (
        <AnimatedNumber value={value} className={valueClass} />
      ) : (
        <p className={valueClass}>{value}</p>
      )}
      {description && <p className="text-muted-foreground text-xs">{description}</p>}
    </Panel>
  )

  if (href) {
    return (
      <Link href={href} className="focus-ring block">
        {card}
      </Link>
    )
  }

  return card
}
