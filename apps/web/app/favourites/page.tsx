import { Breadcrumbs } from '@/components/layout/breadcrumbs'
import { PageHero } from '@/components/ui/page-hero'
import { FavouritesView } from '@/components/favourites/favourites-view'
import { buildMetadata } from '@/lib/seo'

export const metadata = buildMetadata({
  title: 'Favourites',
  description:
    'The drivers, constructors and circuits you have starred, kept in this browser alone. No account, no server, nothing that identifies you.',
  path: '/favourites',
  noindex: true,
})

export default function FavouritesPage() {
  return (
    <div className="space-y-6">
      <Breadcrumbs items={[{ label: 'Home', href: '/' }, { label: 'Favourites' }]} />
      <PageHero
        title="Favourites"
        description="Your starred drivers, constructors and circuits are saved in this browser only. Nothing is sent anywhere."
      />
      <FavouritesView />
    </div>
  )
}
