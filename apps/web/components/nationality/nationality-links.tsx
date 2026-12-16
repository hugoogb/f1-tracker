import Link from 'next/link'

interface NationalityLinksProps {
  heading: string
  links: { label: string; href: string }[]
}

export function NationalityLinks({ heading, links }: NationalityLinksProps) {
  return (
    <nav aria-labelledby="by-nationality-heading" className="space-y-3">
      <h2 id="by-nationality-heading">{heading}</h2>
      <ul className="flex flex-wrap gap-2">
        {links.map((link) => (
          <li key={link.href}>
            <Link
              href={link.href}
              prefetch={false}
              className="border-hairline bg-surface-1 hover:bg-surface-2 focus-ring block border px-3 py-1.5 text-sm transition-colors"
            >
              {link.label}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  )
}
