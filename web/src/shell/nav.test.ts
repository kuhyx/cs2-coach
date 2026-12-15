import { describe, expect, it } from 'vitest'
import { ICONS } from '../lib/icons'
import { NAV } from './nav'

describe('NAV', () => {
  it('five pages on Alt+1..5, each with a known icon', () => {
    expect(NAV.map((n) => [n.to, n.key])).toEqual([['/', '1'], ['/drills', '2'], ['/matches', '3'], ['/practice', '4'], ['/plan', '5']])
    expect(NAV.map((n) => ICONS[n.icon].spoken)).toEqual(['Dashboard', 'Drills', 'Matches', 'Practice inputs', 'Year plan'])
  })
})
