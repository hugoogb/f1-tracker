import { PageHero } from '@/components/ui/page-hero'
import { Panel, PanelContent } from '@/components/ui/panel'
import { FadeIn } from '@/components/ui/motion'
import { buildMetadata } from '@/lib/seo'

export const metadata = buildMetadata({
  title: 'Attributions',
  description:
    'Data sources, licences and trademark notices for F1 Tracker, an unofficial, non-commercial Formula 1 fan project.',
  path: '/attributions',
})

interface SourceEntry {
  name: string
  href: string
  used: string
  licence: string
  licenceHref?: string
}

const DATA_SOURCES: SourceEntry[] = [
  {
    name: 'f1db',
    href: 'https://github.com/f1db/f1db',
    used: 'Seasons, races, circuits and layouts, drivers, constructors, results, qualifying, sprint, pit stops and official standings \u2014 1950 to present. Also supplies the circuit layout drawings.',
    licence: 'CC BY 4.0',
    licenceHref: 'https://creativecommons.org/licenses/by/4.0/',
  },
  {
    name: 'Fast-F1',
    href: 'https://github.com/theOehrly/Fast-F1',
    used: 'Lap-by-lap lap times, tyre stints and qualifying sector times, 2018 to late 2026',
    licence: 'MIT',
    licenceHref: 'https://github.com/theOehrly/Fast-F1/blob/master/LICENSE',
  },
  {
    name: 'OpenF1',
    href: 'https://openf1.org',
    used: 'Lap-by-lap lap times, tyre stints and qualifying sector times for races since late 2026, when Fast-F1 began to require an F1 TV account. Reshaped into the same per-lap tables as Fast-F1, with tyre stints aligned to the pit out-laps. Also the race control messages and weather of every race from 2023, with safety car and red flag periods derived from them. Data from it is shared under the same licence.',
    licence: 'CC BY-NC-SA 4.0',
    licenceHref: 'https://creativecommons.org/licenses/by-nc-sa/4.0/',
  },
  {
    name: 'Natural Earth',
    href: 'https://www.naturalearthdata.com/',
    used: 'Country outlines behind the circuit world map',
    licence: 'Public domain',
    licenceHref: 'https://www.naturalearthdata.com/about/terms-of-use/',
  },
  {
    name: 'Anthropic (Claude)',
    href: 'https://www.anthropic.com',
    used: 'Answers the Engineer chat sidebar. Each question is sent to the Claude API with the data the tools return; nothing a reader types is stored by this site.',
    licence: 'Commercial API terms',
    licenceHref: 'https://www.anthropic.com/legal/commercial-terms',
  },
]

export default function AttributionsPage() {
  return (
    <div className="space-y-10">
      <PageHero
        title="Attributions"
        description="F1 Tracker is an unofficial, non-commercial fan project. Every data source and image it uses is credited here."
      />

      <FadeIn>
        <Panel className="border-primary/40">
          <PanelContent className="space-y-3 pt-6 text-sm leading-relaxed">
            <h2>Trademark notice</h2>
            <p className="text-muted-foreground">
              F1 Tracker is unofficial and is not associated in any way with the Formula 1
              companies. F1, FORMULA ONE, FORMULA 1, FIA FORMULA ONE WORLD CHAMPIONSHIP, GRAND PRIX
              and related marks are trade marks of Formula One Licensing B.V.
            </p>
            <p className="text-muted-foreground">
              Constructor and driver names are used for identification and editorial purposes only.
              No team logos, badges or driver photographs are reproduced on this site.
            </p>
          </PanelContent>
        </Panel>
      </FadeIn>

      <FadeIn>
        <section className="space-y-4">
          <h2>Sources</h2>
          <div className="grid gap-4 md:grid-cols-2">
            {DATA_SOURCES.map((source) => (
              <Panel key={source.name}>
                <PanelContent className="space-y-2 pt-6">
                  <a
                    href={source.href}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-primary font-semibold hover:underline"
                  >
                    {source.name}
                  </a>
                  <p className="text-muted-foreground text-sm">{source.used}</p>
                  <p className="text-xs">
                    <span className="text-muted-foreground">Licence: </span>
                    {source.licenceHref ? (
                      <a
                        href={source.licenceHref}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="hover:underline"
                      >
                        {source.licence}
                      </a>
                    ) : (
                      source.licence
                    )}
                  </p>
                </PanelContent>
              </Panel>
            ))}
          </div>
        </section>
      </FadeIn>

      <FadeIn>
        <section className="space-y-4">
          <h2>Data licence &amp; reuse</h2>
          <Panel>
            <PanelContent className="text-muted-foreground space-y-3 pt-6 text-sm leading-relaxed">
              <p>
                Formula 1 data comes from{' '}
                <a
                  href="https://github.com/f1db/f1db"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-foreground hover:underline"
                >
                  f1db
                </a>
                , licensed{' '}
                <a
                  href="https://creativecommons.org/licenses/by/4.0/"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-foreground hover:underline"
                >
                  CC BY 4.0
                </a>
                . It has been modified: reshaped into a relational schema and augmented with derived
                statistics.
              </p>
              <p>
                Every obligation on this page is attribution. No source used here restricts
                commercial use or requires derived work to carry the same licence.
              </p>
              <p>
                The project&apos;s own source code is MIT licensed. Driver photographs and team
                badges are deliberately not used: every available source carried its own licence,
                trademark or attribution obligation, so drivers and teams are shown as initials on
                the team colour instead.
              </p>
            </PanelContent>
          </Panel>
        </section>
      </FadeIn>

      <FadeIn>
        <section className="space-y-3">
          <h2>Rights holders</h2>
          <p className="text-muted-foreground text-sm leading-relaxed">
            If you hold rights to something used here and believe it is used improperly, please open
            an issue at{' '}
            <a
              href="https://github.com/hugoogb/f1-tracker/issues"
              target="_blank"
              rel="noopener noreferrer"
              className="text-foreground hover:underline"
            >
              github.com/hugoogb/f1-tracker
            </a>{' '}
            and it will be removed promptly.
          </p>
        </section>
      </FadeIn>
    </div>
  )
}
