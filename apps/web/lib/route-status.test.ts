import { existsSync, readdirSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { describe, expect, it } from 'vitest'

const APP = fileURLToPath(new URL('../app', import.meta.url))

const dynamicPages = readdirSync(APP, { recursive: true, encoding: 'utf8' })
  .filter((file) => file.endsWith('page.tsx') && file.includes('['))
  .map((file) => dirname(file))

function segmentsAbove(route: string): string[] {
  const parent = dirname(route)
  return parent === '.' ? ['.'] : [parent, ...segmentsAbove(parent)]
}

describe('unknown dynamic URLs can still answer 404', () => {
  it('finds the dynamic pages', () => {
    expect(dynamicPages.length).toBeGreaterThan(0)
  })

  it.each(dynamicPages)('%s decides 404 above every loading boundary', (route) => {
    const segment = [route, ...segmentsAbove(route)].find((dir) => dir.endsWith(']'))!
    expect(existsSync(join(APP, segment, 'layout.tsx'))).toBe(true)
    expect(
      segmentsAbove(segment).filter((dir) => existsSync(join(APP, dir, 'loading.tsx'))),
    ).toEqual([])
  })
})
