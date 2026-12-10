import { describe, expect, it } from 'vitest'
import { constructorPairCard, driverPairCard } from './pair-card'

type DriverPair = Parameters<typeof driverPairCard>[0]
type ConstructorPair = Parameters<typeof constructorPairCard>[0]

const drivers = (driver1Wins: number, driver2Wins: number, totalRaces: number) =>
  ({
    driver1: { lastName: 'Hamilton', stats: { wins: 106 } },
    driver2: { lastName: 'Senna', stats: { wins: 41 } },
    headToHead: { driver1Wins, driver2Wins, totalRaces },
  }) as DriverPair

describe('driverPairCard', () => {
  it('gives each driver their own finished-ahead count', () => {
    expect(driverPairCard(drivers(248, 107, 363))).toEqual({
      title: 'Hamilton vs Senna',
      subtitle: 'Times finished ahead in 363 races together',
      stats: [
        { label: 'Hamilton', value: '248' },
        { label: 'Senna', value: '107' },
      ],
      alt: 'Hamilton vs Senna. Times finished ahead in 363 races together: Hamilton 248, Senna 107',
    })
  })

  it('shows career wins, not 0-0, when two eras never met', () => {
    const card = driverPairCard(drivers(0, 0, 0))
    expect(card.stats.map((stat) => stat.value)).toEqual(['106', '41'])
    expect(card.alt).toBe(
      'Hamilton vs Senna. Never raced each other. Career wins: Hamilton 106, Senna 41',
    )
  })
})

describe('constructorPairCard', () => {
  it('gives each team its own better-result count', () => {
    const card = constructorPairCard({
      constructor1: { name: 'Ferrari', stats: { wins: 250 } },
      constructor2: { name: 'McLaren', stats: { wins: 203 } },
      headToHead: { constructor1Wins: 473, constructor2Wins: 357, totalRaces: 830 },
    } as ConstructorPair)
    expect(card.subtitle).toBe('Better results in 830 races together')
    expect(card.stats).toEqual([
      { label: 'Ferrari', value: '473' },
      { label: 'McLaren', value: '357' },
    ])
  })
})
