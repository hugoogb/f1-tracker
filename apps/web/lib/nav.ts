export interface NavItem {
  label: string
  href: string
  description?: string
}

export interface NavGroup {
  label: string
  href?: string
  items?: readonly NavItem[]
}

export const NAV_GROUPS: readonly NavGroup[] = [
  {
    label: 'Season',
    items: [
      { label: 'Current season', href: '/seasons/current' },
      { label: 'All seasons', href: '/seasons' },
      { label: 'Champions', href: '/champions' },
      {
        label: 'Best seasons',
        href: '/best-seasons',
        description: 'Title fights ranked by how close they were',
      },
    ],
  },
  { label: 'Drivers', href: '/drivers' },
  { label: 'Teams', href: '/constructors' },
  { label: 'Circuits', href: '/circuits' },
  {
    label: 'Stats',
    items: [
      { label: 'Records', href: '/records' },
      { label: 'Compare', href: '/compare' },
      {
        label: 'Best seasons',
        href: '/best-seasons',
        description: 'Title fights ranked by how close they were',
      },
    ],
  },
]

export function isActiveHref(pathname: string, href: string): boolean {
  if (href === '/') return pathname === '/'
  if (href === '/seasons/current') return false
  return pathname === href || pathname.startsWith(`${href}/`)
}

export function activeGroup(pathname: string): string | null {
  const group = NAV_GROUPS.find((g) =>
    g.items
      ? g.items.some((item) => isActiveHref(pathname, item.href))
      : isActiveHref(pathname, g.href!),
  )
  return group?.label ?? null
}
