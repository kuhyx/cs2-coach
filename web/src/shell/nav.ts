import type { IconId } from '../lib/icons'

export interface NavItem {
  to: string
  icon: IconId
  /** Alt+<key> accelerator. */
  key: string
}

export const NAV: NavItem[] = [
  { to: '/', icon: 'nav.dashboard', key: '1' },
  { to: '/drills', icon: 'nav.drills', key: '2' },
  { to: '/matches', icon: 'nav.matches', key: '3' },
  { to: '/practice', icon: 'nav.practice', key: '4' },
  { to: '/plan', icon: 'nav.plan', key: '5' },
  { to: '/reviews', icon: 'nav.reviews', key: '6' },
]
