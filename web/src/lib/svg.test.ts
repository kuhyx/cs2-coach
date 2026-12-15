import { describe, expect, it } from 'vitest'
import { lineChart, ring, sparkline, stack } from './svg'

const texts = (el: Element, sel: string) => [...el.querySelectorAll(sel)].map((x) => x.textContent)

describe('lineChart', () => {
  it('draws grid, month labels, target zone, marker, area and dots', () => {
    const svg = lineChart({
      label: 'Rating',
      series: [
        { points: [{ date: '2026-12-15', y: 1000 }, { date: '2027-02-10', y: 3000, tip: 'tip!' }], cls: 's-main', area: true },
        { points: [], cls: 's-none' },
      ],
      target: 2000,
      higher: true,
      mark: '2027-01-10',
    })
    expect(svg.namespaceURI).toBe('http://www.w3.org/2000/svg')
    expect(svg.getAttribute('aria-label')).toBe('Rating')
    expect(svg.getAttribute('viewBox')).toBe('0 0 640 240')
    // y ticks 1000..3000 in steps of 500, month ticks on the 1st (year on January).
    expect(texts(svg, '.grid text[text-anchor="end"]')).toEqual(['1000', '1500', '2000', '2500', '3000'])
    expect(texts(svg, '.grid text[text-anchor="middle"]')).toEqual(['2027', '02'])
    const zone = svg.querySelector('.pass-zone')
    expect(zone?.getAttribute('y')).toBe('12')
    expect(svg.querySelector('line.target')).not.toBeNull()
    expect(svg.querySelector('line.mark')).not.toBeNull()
    expect(svg.querySelectorAll('g.series')).toHaveLength(1)
    expect(svg.querySelector('.s-main path.area')?.getAttribute('d')).toMatch(/Z$/)
    expect(svg.querySelector('.s-main path.line')?.getAttribute('d')).toMatch(/^M48\.0,.*L628\.0,/)
    expect(texts(svg, 'circle title')).toEqual(['2026-12-15: 1000', 'tip!'])
  })

  it('shades below the target when lower is better, skips dots, hides an outside marker', () => {
    const svg = lineChart({
      label: 'x',
      series: [{ points: [{ date: '2026-12-15', y: 5 }, { date: '2026-12-20', y: 15 }], cls: 'a', dots: false, area: true }],
      target: 10,
      higher: false,
      mark: '2030-01-01',
      width: 100,
      height: 50,
      yMin: 0,
      yMax: 20,
    })
    expect(svg.getAttribute('viewBox')).toBe('0 0 100 50')
    const zone = svg.querySelector('.pass-zone')
    expect(Number(zone?.getAttribute('y')) + Number(zone?.getAttribute('height'))).toBe(26)
    expect(svg.querySelector('circle')).toBeNull()
    expect(svg.querySelector('line.mark')).toBeNull()
    // A short range labels its first day's month.
    expect(texts(svg, '.grid text[text-anchor="middle"]')).toEqual(['12'])
  })

  it('target line without a pass zone', () => {
    const svg = lineChart({ label: 'x', series: [{ points: [{ date: '2026-12-15', y: 1 }], cls: 'a' }], target: 3 })
    expect(svg.querySelector('line.target')).not.toBeNull()
    expect(svg.querySelector('.pass-zone')).toBeNull()
    // A single point gets no area even when asked.
    expect(svg.querySelector('path.area')).toBeNull()
  })

  it('copes with no data and a flat line', () => {
    const blank = lineChart({ label: 'none', series: [] })
    expect(blank.querySelectorAll('.grid line').length).toBeGreaterThan(0)
    expect(blank.querySelector('g.series')).toBeNull()

    const flat = lineChart({ label: 'flat', series: [{ points: [{ date: '2026-12-15', y: 7 }], cls: 'a' }] })
    expect(texts(flat, '.grid text[text-anchor="end"]')).toEqual(['6', '6.5', '7', '7.5', '8'])
  })

  it('draws no grid when the forced range is upside down', () => {
    const svg = lineChart({ label: 'neg', series: [{ points: [{ date: '2026-12-15', y: -5 }], cls: 'a' }], yMin: 0 })
    expect(svg.querySelectorAll('.grid line')).toHaveLength(0)
  })
})

describe('sparkline', () => {
  it('colours points by the pass rule', () => {
    const svg = sparkline([4, 12, 9], 10, true, 'Spray')
    expect(svg.getAttribute('aria-label')).toBe('Spray')
    expect(svg.querySelector('path.line')).not.toBeNull()
    expect([...svg.querySelectorAll('circle')].map((c) => c.getAttribute('class'))).toEqual(['bad', 'ok', 'bad'])
    expect(texts(svg, 'circle title')).toEqual(['4', '12', '9'])
  })

  it('a single value sits in the middle without a line', () => {
    const svg = sparkline([3], 3, false, 'x')
    expect(svg.querySelector('path')).toBeNull()
    const c = svg.querySelector('circle')
    expect(c?.getAttribute('cx')).toBe('80')
    expect(c?.getAttribute('class')).toBe('ok')
  })
})

describe('ring and stack', () => {
  it('ring clamps its share', () => {
    const full = ring(2, '7', 'Month', 'ring-alt')
    expect(full.getAttribute('class')).toBe('ring ring-alt')
    const dash = full.querySelector('.ring-fg')?.getAttribute('stroke-dasharray')?.split(' ')
    expect(dash?.[0]).toBe(dash?.[1])
    expect(ring(-1, '0', 'x').querySelector('.ring-fg')?.getAttribute('stroke-dasharray')).toMatch(/^0\.0 /)
    expect(ring(0.5, 'c', 'x').getAttribute('class')).toBe('ring')
    expect(full.querySelector('text')?.textContent).toBe('7')
  })

  it('stack lays parts side by side', () => {
    const svg = stack([{ v: 30, cls: 'a', tip: 'A' }, { v: 10, cls: 'b', tip: 'B' }], 'log')
    const rects = [...svg.querySelectorAll('rect')]
    expect(rects.map((r) => [r.getAttribute('x'), r.getAttribute('width')])).toEqual([['0', '75'], ['75', '25']])
    expect(texts(svg, 'title')).toEqual(['A', 'B'])
    expect(stack([{ v: 0, cls: 'a', tip: '' }], 'zero').querySelector('rect')?.getAttribute('width')).toBe('0')
  })
})
