// Inline SVG charts, no library. Colours come from CSS classes (tokens), not from here.
import { dayNumber } from './logic'

const NS = 'http://www.w3.org/2000/svg'

function s<K extends keyof SVGElementTagNameMap>(tag: K, attrs: Record<string, string | number> = {}, ...kids: (Node | string)[]): SVGElementTagNameMap[K] {
  const el = document.createElementNS(NS, tag)
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, String(v))
  el.append(...kids)
  return el
}

export interface Pt {
  date: string
  y: number
  tip?: string
}

export interface Series {
  points: Pt[]
  cls: string
  dots?: boolean
  area?: boolean
}

export interface LineOpts {
  series: Series[]
  target?: number
  /** Shade the side of the target line that counts as a pass. */
  higher?: boolean
  yMin?: number
  yMax?: number
  xFrom?: string
  xTo?: string
  /** Vertical marker, e.g. today. */
  mark?: string
  width?: number
  height?: number
  label: string
}

function niceStep(span: number, ticks: number): number {
  const raw = span / ticks
  const mag = 10 ** Math.floor(Math.log10(raw))
  return [1, 2, 2.5, 5, 10].map((m) => m * mag).find((m) => m >= raw) ?? raw
}

export function lineChart(o: LineOpts): SVGSVGElement {
  const W = o.width ?? 640
  const H = o.height ?? 240
  const P = { l: 48, r: 12, t: 12, b: 24 }
  const all = o.series.flatMap((x) => x.points)
  const xs = all.map((p) => dayNumber(p.date)).concat(o.xFrom ? [dayNumber(o.xFrom)] : [], o.xTo ? [dayNumber(o.xTo)] : [])
  const ys = all.map((p) => p.y).concat(o.target !== undefined ? [o.target] : [])
  let x0 = Math.min(...xs)
  let x1 = Math.max(...xs)
  if (!Number.isFinite(x0)) x0 = x1 = 0
  if (x1 === x0) x1 = x0 + 1
  let y0 = o.yMin ?? Math.min(...ys)
  let y1 = o.yMax ?? Math.max(...ys)
  if (!Number.isFinite(y0)) [y0, y1] = [0, 1]
  if (y1 === y0) [y0, y1] = [y0 - 1, y1 + 1]
  const step = niceStep(y1 - y0, 4)
  y0 = o.yMin ?? Math.floor(y0 / step) * step
  y1 = o.yMax ?? Math.ceil(y1 / step) * step
  const X = (d: number) => P.l + ((d - x0) / (x1 - x0)) * (W - P.l - P.r)
  const Y = (v: number) => H - P.b - ((v - y0) / (y1 - y0)) * (H - P.t - P.b)

  const svg = s('svg', { viewBox: `0 0 ${W} ${H}`, class: 'chart', role: 'img', 'aria-label': o.label, preserveAspectRatio: 'none' })
  const grid = s('g', { class: 'grid' })
  for (let v = y0; v <= y1 + 1e-9; v += step) {
    grid.append(s('line', { x1: P.l, x2: W - P.r, y1: Y(v), y2: Y(v) }))
    grid.append(s('text', { x: P.l - 6, y: Y(v) + 4, 'text-anchor': 'end' }, String(Math.round(v * 100) / 100)))
  }
  const months = new Set<string>()
  for (let d = x0; d <= x1; d++) {
    const iso = new Date(d * 86_400_000).toISOString()
    const key = iso.slice(0, 7)
    if (iso.slice(8, 10) === '01' || (d === x0 && x1 - x0 < 40)) {
      if (months.has(key) && x1 - x0 >= 40) continue
      months.add(key)
      grid.append(s('text', { x: X(d), y: H - 6, 'text-anchor': 'middle' }, iso.slice(5, 7) === '01' ? iso.slice(0, 4) : iso.slice(5, 7)))
    }
  }
  svg.append(grid)

  if (o.target !== undefined) {
    const ty = Y(o.target)
    if (o.higher !== undefined) {
      const [top, bottom] = o.higher ? [P.t, ty] : [ty, H - P.b]
      svg.append(s('rect', { class: 'pass-zone', x: P.l, y: top, width: W - P.l - P.r, height: Math.max(0, bottom - top) }))
    }
    svg.append(s('line', { class: 'target', x1: P.l, x2: W - P.r, y1: ty, y2: ty }))
  }
  if (o.mark) {
    const mx = X(dayNumber(o.mark))
    if (mx >= P.l && mx <= W - P.r) svg.append(s('line', { class: 'mark', x1: mx, x2: mx, y1: P.t, y2: H - P.b }))
  }
  for (const ser of o.series) {
    const pts = ser.points.map((p) => [X(dayNumber(p.date)), Y(p.y)] as const)
    if (!pts.length) continue
    const d = pts.map(([x, y], i) => `${i ? 'L' : 'M'}${x.toFixed(1)},${y.toFixed(1)}`).join('')
    const g = s('g', { class: `series ${ser.cls}` })
    if (ser.area && pts.length > 1) g.append(s('path', { class: 'area', d: `${d}L${pts[pts.length - 1][0]},${H - P.b}L${pts[0][0]},${H - P.b}Z` }))
    g.append(s('path', { class: 'line', d }))
    if (ser.dots !== false)
      ser.points.forEach((p, i) => g.append(s('circle', { cx: pts[i][0], cy: pts[i][1], r: 3.5 }, s('title', {}, p.tip ?? `${p.date}: ${p.y}`))))
    svg.append(g)
  }
  return svg
}

/** Small trend line with a target line; pass points coloured. */
export function sparkline(vals: number[], target: number, higher: boolean, label: string): SVGSVGElement {
  const W = 160
  const H = 40
  const all = vals.concat(target)
  const lo = Math.min(...all)
  const hi = Math.max(...all)
  const span = hi - lo || 1
  const X = (i: number) => (vals.length < 2 ? W / 2 : 4 + (i / (vals.length - 1)) * (W - 8))
  const Y = (v: number) => H - 4 - ((v - lo) / span) * (H - 8)
  const svg = s('svg', { viewBox: `0 0 ${W} ${H}`, class: 'spark', role: 'img', 'aria-label': label })
  svg.append(s('line', { class: 'target', x1: 0, x2: W, y1: Y(target), y2: Y(target) }))
  if (vals.length > 1) svg.append(s('path', { class: 'line', d: vals.map((v, i) => `${i ? 'L' : 'M'}${X(i)},${Y(v)}`).join('') }))
  vals.forEach((v, i) => {
    const ok = higher ? v >= target : v <= target
    svg.append(s('circle', { cx: X(i), cy: Y(v), r: 3, class: ok ? 'ok' : 'bad' }, s('title', {}, String(v))))
  })
  return svg
}

/** Progress ring, 0..1, with a centre value. */
export function ring(share: number, centre: string, label: string, cls = ''): SVGSVGElement {
  const R = 42
  const C = 2 * Math.PI * R
  const v = Math.max(0, Math.min(1, share))
  return s('svg', { viewBox: '0 0 100 100', class: `ring ${cls}`.trim(), role: 'img', 'aria-label': label },
    s('circle', { class: 'ring-bg', cx: 50, cy: 50, r: R }),
    s('circle', { class: 'ring-fg', cx: 50, cy: 50, r: R, 'stroke-dasharray': `${(v * C).toFixed(1)} ${C.toFixed(1)}`, transform: 'rotate(-90 50 50)' }),
    s('text', { x: 50, y: 50, 'text-anchor': 'middle', 'dominant-baseline': 'central', class: 'ring-text' }, centre))
}

/** Horizontal stacked bar of shares that add up to ~100. */
export function stack(parts: { v: number; cls: string; tip: string }[], label: string): SVGSVGElement {
  const total = parts.reduce((a, p) => a + p.v, 0) || 1
  const svg = s('svg', { viewBox: '0 0 100 8', class: 'stack', role: 'img', 'aria-label': label, preserveAspectRatio: 'none' })
  let x = 0
  for (const p of parts) {
    const w = (p.v / total) * 100
    svg.append(s('rect', { x, y: 0, width: w, height: 8, class: p.cls }, s('title', {}, p.tip)))
    x += w
  }
  return svg
}
